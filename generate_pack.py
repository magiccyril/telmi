#!/usr/bin/env python3
"""
Génère un pack d'histoire Telmi à partir d'un dossier de fichiers MP3.
Usage: python3 generate_pack.py <dossier_mp3>
"""

import io
import json
import os
import shutil
import subprocess
import sys
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from mutagen.id3 import ID3
from PIL import Image, ImageDraw, ImageFont

PIPER_BIN = Path.home() / "Library/Python/3.9/bin/piper"
BEATRICE_MODEL = Path(__file__).parent / "piper_models/fr_FR-beatrice.onnx"
IMAGE_SIZE = (640, 480)
CARTOUCHE_RATIO = 0.17
FONT_PATH = "/System/Library/Fonts/Helvetica.ttc"
FONT_BOLD_INDEX = 1


# --- TTS ---

def tts(text: str, output_mp3: Path) -> None:
    wav = output_mp3.with_suffix(".wav")
    subprocess.run(
        [str(PIPER_BIN), "--model", str(BEATRICE_MODEL), "--output_file", str(wav)],
        input=text.encode(),
        capture_output=True,
        check=True,
    )
    subprocess.run(
        ["ffmpeg", "-i", str(wav), "-ar", "44100", "-codec:a", "libmp3lame",
         "-b:a", "128k", str(output_mp3), "-y", "-loglevel", "quiet"],
        check=True,
    )
    wav.unlink()


# --- MP3 metadata ---

def extract_cover(mp3_path: Path) -> Optional[bytes]:
    try:
        tags = ID3(mp3_path)
        for key in tags:
            if key.startswith("APIC"):
                return tags[key].data
    except Exception:
        pass
    return None


def extract_title(mp3_path: Path) -> str:
    try:
        tags = ID3(mp3_path)
        if "TIT2" in tags:
            return str(tags["TIT2"]).strip()
    except Exception:
        pass
    return mp3_path.stem


# --- Images ---

def _load_font(size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(FONT_PATH, size, index=FONT_BOLD_INDEX)
    except Exception:
        return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.split()
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] > max_width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def make_cover_image(cover_data: Optional[bytes], output_path: Path, size: tuple = IMAGE_SIZE) -> None:
    if cover_data:
        img = Image.open(io.BytesIO(cover_data)).convert("RGB").resize(size, Image.LANCZOS)
    else:
        img = Image.new("RGB", size, (180, 180, 180))
    img.save(output_path, "PNG")


def make_image(cover_data: Optional[bytes], title: str, output_path: Path) -> None:
    w, h = IMAGE_SIZE

    if cover_data:
        img = Image.open(io.BytesIO(cover_data)).convert("RGB").resize(IMAGE_SIZE, Image.LANCZOS)
    else:
        img = Image.new("RGB", IMAGE_SIZE, (180, 180, 180))

    draw = ImageDraw.Draw(img)

    cartouche_h = int(h * CARTOUCHE_RATIO)
    cartouche_y = h - cartouche_h

    # Cartouche blanc avec fine bordure grise en haut
    draw.rectangle([(0, cartouche_y), (w, h)], fill="white")
    draw.line([(0, cartouche_y), (w, cartouche_y)], fill=(200, 200, 200), width=2)

    font = _load_font(32)
    lines = _wrap_text(draw, title, font, w - 40)

    line_height = draw.textbbox((0, 0), "Ag", font=font)[3] + 4
    total_h = line_height * len(lines) - 4
    y = cartouche_y + (cartouche_h - total_h) / 2

    for line in lines:
        text_w = draw.textbbox((0, 0), line, font=font)[2]
        draw.text(((w - text_w) / 2, y), line, fill="black", font=font)
        y += line_height

    img.save(output_path, "PNG")


# --- Nodes ---

def generate_nodes(episode_count: int) -> dict:
    stages: dict = {}
    actions: dict = {}

    stages["menu"] = {
        "image": "menu.png",
        "audio": "menu.mp3",
        "ok": {"action": "episodes", "index": 0},
        "home": {"action": "end", "index": 0},
        "control": {"ok": True, "home": True, "autoplay": True},
    }

    choice_stage_ids = []
    for i in range(episode_count):
        choice_id = f"ep{i}_choice"
        content_id = f"ep{i}_content"
        next_index = (i + 1) % episode_count

        stages[choice_id] = {
            "image": f"ep{i}.png",
            "audio": f"ep{i}_title.mp3",
            "ok": {"action": f"play_ep{i}", "index": 0},
            "home": {"action": "start", "index": 0},
            "control": {"ok": True, "home": True, "autoplay": False},
        }
        stages[content_id] = {
            "image": None,
            "audio": f"ep{i}.mp3",
            "ok": {"action": "episodes", "index": next_index},
            "home": {"action": "episodes", "index": i},
            "control": {"ok": True, "home": True, "autoplay": True},
        }

        choice_stage_ids.append(choice_id)
        actions[f"play_ep{i}"] = [{"stage": content_id}]

    actions["start"] = [{"stage": "menu"}]
    actions["episodes"] = [{"stage": sid} for sid in choice_stage_ids]
    actions["end"] = []

    return {
        "startAction": {"action": "start", "index": 0},
        "inventory": [],
        "stages": stages,
        "actions": actions,
    }


# --- Main ---

def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python3 generate_pack.py <dossier_mp3>")
        sys.exit(1)

    input_dir = Path(sys.argv[1]).resolve()
    if not input_dir.is_dir():
        print(f"Erreur : {input_dir} n'est pas un dossier")
        sys.exit(1)

    mp3_files = sorted(input_dir.glob("*.mp3"))
    if not mp3_files:
        print("Aucun fichier MP3 trouvé dans ce dossier")
        sys.exit(1)

    print(f"{len(mp3_files)} fichier(s) MP3 trouvé(s)\n")

    suggested = input_dir.name
    pack_title = input(f"Titre du pack [{suggested}] : ").strip() or suggested

    default_question = "Quelle histoire veux-tu écouter ?"
    menu_question_input = input(f"Question du menu [{default_question}] : ").strip()
    menu_question = menu_question_input or default_question

    # Prépare le dossier de sortie
    safe_name = "".join(c if c.isalnum() or c in " -_" else "_" for c in pack_title).strip().replace(" ", "_")
    out_dir = input_dir.parent / f"{safe_name}_pack"
    out_dir.mkdir(exist_ok=True)
    audios_dir = out_dir / "audios"
    images_dir = out_dir / "images"
    audios_dir.mkdir(exist_ok=True)
    images_dir.mkdir(exist_ok=True)

    # Extraction des métadonnées
    episodes = []
    for mp3_file in mp3_files:
        episodes.append({
            "path": mp3_file,
            "title": extract_title(mp3_file),
            "cover": extract_cover(mp3_file),
        })

    print("Épisodes détectés :")
    for i, ep in enumerate(episodes):
        print(f"  {i+1}. {ep['title']}")

    # Images
    print("\nGénération des images...")
    source_title_png = input_dir / "title.png"
    if source_title_png.exists():
        pack_cover = source_title_png.read_bytes()
        print(f"  Couverture : title.png trouvé dans le dossier source")
    else:
        pack_cover = episodes[0]["cover"]
    make_cover_image(pack_cover, out_dir / "title.png", size=(512, 512))
    make_cover_image(pack_cover, images_dir / "menu.png")
    print(f"  title.png / menu.png")

    for i, ep in enumerate(episodes):
        make_image(ep["cover"], ep["title"], images_dir / f"ep{i}.png")
        print(f"  ep{i}.png : {ep['title']}")

    # TTS
    print("\nGénération des audios TTS (Béatrice)...")
    tts(pack_title, out_dir / "title.mp3")
    print(f"  title.mp3 : {pack_title}")
    tts(menu_question, audios_dir / "menu.mp3")
    print(f"  menu.mp3  : {menu_question}")

    for i, ep in enumerate(episodes):
        tts(ep["title"], audios_dir / f"ep{i}_title.mp3")
        print(f"  ep{i}_title.mp3 : {ep['title']}")

    # Copie des épisodes
    print("\nCopie des épisodes audio...")
    for i, ep in enumerate(episodes):
        shutil.copy2(ep["path"], audios_dir / f"ep{i}.mp3")
        print(f"  ep{i}.mp3 ← {ep['path'].name}")

    # metadata.json
    metadata = {
        "title": pack_title,
        "uuid": str(uuid.uuid4()),
        "image": "title.png",
        "version": "1",
        "description": "",
        "age": 3,
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2))

    # nodes.json
    nodes = generate_nodes(len(episodes))
    (out_dir / "nodes.json").write_text(json.dumps(nodes, ensure_ascii=False, indent=2))

    # ZIP
    print("\nCréation du ZIP...")
    zip_path = input_dir.parent / f"{safe_name}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in out_dir.rglob("*"):
            if file_path.is_file():
                zf.write(file_path, file_path.relative_to(out_dir))

    print(f"\nPack généré : {zip_path}")
    print(f"Dossier     : {out_dir}")


if __name__ == "__main__":
    main()
