#!/usr/bin/env python3
"""
Télécharge tous les épisodes d'un podcast Radio France et les convertit en MP3 avec tags ID3.
Usage : python3 download_podcast.py                          # mode recherche interactif
         python3 download_podcast.py <URL_podcast>            # URL directe
         python3 download_podcast.py <URL_podcast> <dossier>  # URL + dossier de sortie
"""

import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Optional

API_BASE = "https://api.radiofrance.fr/v1"
HEADERS = {
    "Accept": "application/x.radiofrance.mobileapi+json",
    "User-Agent": "AppRF",
    "x-token": "9ab343ce-cae2-4bdb-90ca-526a3dede870",
}
STATIONS = {
    "1": "France Inter",
    "2": "France Info",
    "4": "France Musique",
    "5": "France Culture",
    "6": "FIP",
    "7": "Mouv'",
}


# --- API ---

def api_get(path: str) -> dict:
    req = urllib.request.Request(f"{API_BASE}{path}", headers=HEADERS)
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def search_shows(query: str) -> list:
    """Retourne la liste des podcasts correspondant à la recherche."""
    data = api_get(f"/stations/search?value={urllib.parse.quote(query)}&include=show")
    results = []
    for item in data.get("data", []):
        ri = item.get("resultItems", {})
        if ri.get("model") == "show":
            station = STATIONS.get(ri.get("stationId", ""), f"Station {ri.get('stationId', '?')}")
            results.append({
                "id": ri["id"],
                "title": re.sub(r"<[^>]+>", "", ri.get("title", "")),
                "station": station,
            })
    return results


def pick_show_interactively():
    """Mode recherche interactif : retourne (show_id, show_title)."""
    while True:
        query = input("\nRecherche : ").strip()
        if not query:
            continue

        results = search_shows(query)
        if not results:
            print("Aucun résultat. Essaie un autre mot-clé.")
            continue

        print()
        for i, r in enumerate(results, 1):
            print(f"  {i}. {r['title']}  ({r['station']})")

        choice = input(f"\nChoix [1] : ").strip() or "1"
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(results):
                selected = results[idx]
                return selected["id"], selected["title"]
        except ValueError:
            pass
        print("Choix invalide.")


def get_show_id(slug: str):
    """Retourne (show_id, show_title) depuis le slug URL."""
    data = api_get(f"/stations/search?value={urllib.parse.quote(slug)}&include=show")
    for item in data.get("data", []):
        ri = item.get("resultItems", {})
        if ri.get("model") == "show":
            return ri["id"], ri.get("title", slug)
    raise SystemExit(f"Podcast introuvable pour le slug : {slug}")


def get_all_episodes(show_id: str) -> list:
    """Récupère tous les épisodes via pagination par date (100 par page)."""
    episodes = []
    seen_ids = set()
    before_ts = None

    while True:
        path = (
            f"/shows/{show_id}/diffusions"
            f"?filter%5Bmanifestations%5D%5Bexists%5D=true&include=show"
        )
        if before_ts is not None:
            path += f"&filter%5BstartTime%5D%5Blt%5D={before_ts}"

        data = api_get(path)
        items = data.get("data", [])
        if not items:
            break

        new_items = [i for i in items if i["diffusions"]["id"] not in seen_ids]
        if not new_items:
            break

        for i in new_items:
            seen_ids.add(i["diffusions"]["id"])
        episodes.extend(new_items)

        oldest_ts = min(i["diffusions"].get("startTime", 0) for i in new_items)
        before_ts = oldest_ts

    return episodes


def get_audio_url(manifestation_ids: list) -> Optional[str]:
    """Retourne l'URL audio de type 'complet' et téléchargeable."""
    candidates = []
    for mid in manifestation_ids:
        try:
            manif = api_get(f"/manifestations/{mid}")["data"]["manifestations"]
            if manif.get("isDownloadable"):
                candidates.append(manif)
        except Exception:
            continue
    # Priorité : complet > autre type
    for m in candidates:
        if m.get("type") == "complet":
            return m["url"]
    return candidates[0]["url"] if candidates else None


def get_image_url(visuals: list, main_image: str) -> Optional[str]:
    """Construit l'URL de l'image de l'épisode."""
    if visuals:
        vmap = {v["name"]: v["visual_uuid"] for v in visuals}
        chosen = vmap.get("square_banner") or vmap.get("square_visual") or visuals[0]["visual_uuid"]
    else:
        chosen = main_image
    if not chosen:
        return None
    return f"{API_BASE}/services/embed/image/{chosen}?preset=568x568"


# --- Téléchargement ---

def download_file(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "AppRF"})
    with urllib.request.urlopen(req) as resp, open(dest, "wb") as f:
        shutil.copyfileobj(resp, f)


def download_show_cover(episodes: list, out_dir: Path) -> None:
    """Télécharge la couverture du podcast (commune à tous les épisodes) en title.png."""
    title_png = out_dir / "title.png"
    if title_png.exists():
        return
    if not episodes:
        return
    ep = episodes[0]["diffusions"]
    img_url = get_image_url(ep.get("visuals", []), ep.get("mainImage"))
    if not img_url:
        return
    tmp = out_dir / "_tmp_cover.jpg"
    try:
        download_file(img_url, tmp)
        subprocess.run(
            ["ffmpeg", "-i", str(tmp), str(title_png), "-y", "-loglevel", "quiet"],
            check=True,
        )
        print(f"  Couverture : title.png")
    except Exception as e:
        print(f"  Couverture non disponible : {e}")
    finally:
        if tmp.exists():
            tmp.unlink()


def convert_to_mp3(src: Path, dest: Path, title: str, date_str: str, cover: Optional[Path]) -> None:
    cmd = ["ffmpeg", "-i", str(src)]
    if cover:
        cmd += ["-i", str(cover), "-map", "0:a", "-map", "1:v", "-disposition:v", "attached_pic"]
    cmd += [
        "-codec:a", "libmp3lame", "-b:a", "128k", "-ar", "44100",
        "-id3v2_version", "3",
        "-metadata", f"title={title}",
        "-metadata", f"date={date_str}",
        str(dest), "-y", "-loglevel", "quiet",
    ]
    subprocess.run(cmd, check=True)


# --- Main ---

def safe_name(text: str, max_len: int = 60) -> str:
    return re.sub(r"[^\w\s-]", "", text).strip().replace(" ", "_")[:max_len]


def safe_folder_name(text: str) -> str:
    return re.sub(r"[/\\:*?\"<>|]", "", text).strip()


def find_existing(out_dir: Path, title: str) -> Optional[Path]:
    """Cherche un MP3 existant par titre, quel que soit son préfixe numérique."""
    target = safe_name(title)
    for f in out_dir.glob("*.mp3"):
        if target in f.stem:
            return f
    return None


def renumber_files(out_dir: Path, episodes: list) -> None:
    """Renomme les fichiers pour maintenir l'ordre correct après ajout de nouveaux épisodes."""
    total = len(episodes)
    pad = len(str(total))
    for idx, item in enumerate(episodes, start=1):
        title = item["diffusions"]["title"]
        existing = find_existing(out_dir, title)
        if not existing:
            continue
        expected = out_dir / f"{str(idx).zfill(pad)}_{safe_name(title)}.mp3"
        if existing != expected:
            existing.rename(expected)


def main() -> None:
    if len(sys.argv) < 2:
        show_id, show_title = pick_show_interactively()
        out_dir = Path(safe_folder_name(show_title))
    else:
        podcast_url = sys.argv[1].rstrip("/")
        slug = podcast_url.split("/")[-1]
        out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(slug)
        print(f"Recherche du podcast '{slug}'...")
        show_id, show_title = get_show_id(slug)
        print(f"Trouvé : {show_title} (id: {show_id})")

    print("Récupération des épisodes...")
    episodes = get_all_episodes(show_id)

    # Tri antichronologique (plus récent en premier = 001)
    episodes.sort(key=lambda x: x["diffusions"].get("startTime", 0), reverse=True)
    total = len(episodes)
    print(f"{total} épisode(s) trouvé(s)\n")

    out_dir.mkdir(parents=True, exist_ok=True)
    download_show_cover(episodes, out_dir)

    pad = len(str(total))
    new_count = 0

    for idx, item in enumerate(episodes, start=1):
        ep = item["diffusions"]
        title = ep["title"]
        timestamp = ep.get("startTime", 0)
        date_str = datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d")
        num = str(idx).zfill(pad)

        if find_existing(out_dir, title):
            print(f"[{idx}/{total}] Déjà téléchargé : {title}")
            continue

        print(f"[{idx}/{total}] {title} ({date_str})")

        manif_ids = ep.get("relationships", {}).get("manifestations", [])
        audio_url = get_audio_url(manif_ids)
        if not audio_url:
            print(f"  → Pas d'audio disponible, épisode ignoré")
            continue

        img_url = get_image_url(ep.get("visuals", []), ep.get("mainImage"))
        mp3_path = out_dir / f"{num}_{safe_name(title)}.mp3"
        tmp_audio = out_dir / f"_tmp_{num}.m4a"
        tmp_img = out_dir / f"_tmp_{num}.jpg"

        try:
            download_file(audio_url, tmp_audio)

            cover = None
            if img_url:
                try:
                    download_file(img_url, tmp_img)
                    cover = tmp_img
                except Exception:
                    pass

            convert_to_mp3(tmp_audio, mp3_path, title, date_str, cover)
            print(f"  → {mp3_path.name}")
            new_count += 1
        except Exception as e:
            print(f"  → Erreur : {e}")
            if mp3_path.exists():
                mp3_path.unlink()
        finally:
            if tmp_audio.exists():
                tmp_audio.unlink()
            if tmp_img.exists():
                tmp_img.unlink()

    if new_count > 0:
        print(f"\nRenumérotation des fichiers...")
        renumber_files(out_dir, episodes)

    print(f"\nTerminé. {new_count} nouvel(aux) épisode(s). Fichiers dans : {out_dir.resolve()}")


if __name__ == "__main__":
    main()
