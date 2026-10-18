#!/usr/bin/env python3
"""
Coupe les pubs en début d'épisode : on cherche le générique de l'émission (un extrait de
référence de quelques secondes) au début de chaque MP3 et on supprime tout ce qui le précède.
Les pubs insérées au téléchargement (Acast…) changent de durée d'un épisode à l'autre, le
générique non.
"""

import hashlib
import subprocess
from pathlib import Path
from typing import Optional

import numpy as np
from mutagen.id3 import ID3, TXXX

SR = 8000
HOP = 400            # trames de 50 ms
SEARCH_SECONDS = 180  # on ne cherche le générique que dans les 3 premières minutes
REF_SECONDS = 5
THRESHOLD = 0.8      # corrélation : ~1 sur le générique, ~0,5 ailleurs
MARGIN = 0.3        # on coupe un peu avant le générique, pour ne pas en rogner le début
TAG = "telmi_intro"  # TXXX posé sur chaque MP3 examiné, pour ne pas le refaire


def _decode(path: Path, start: float = 0, duration: float = SEARCH_SECONDS) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "quiet", "-ss", str(start), "-t", str(duration), "-i", str(path),
         "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32)


def _features(samples: np.ndarray) -> np.ndarray:
    """Énergie (log) de 31 bandes de fréquence par trame de 50 ms : robuste au volume et à
    l'encodage, assez précis pour reconnaître un même passage."""
    n = len(samples) // HOP
    frames = samples[:n * HOP].reshape(n, HOP) * np.hanning(HOP)
    spec = np.abs(np.fft.rfft(frames, axis=1))[:, 5:160]
    bands = np.log1p(spec.reshape(n, 31, 5).sum(2))
    return bands - bands.mean(1, keepdims=True)


def ref_id(ref: Path) -> str:
    return hashlib.sha1(ref.read_bytes()).hexdigest()[:8]


def save_reference(mp3: Path, start: float, ref: Path) -> None:
    """Enregistre REF_SECONDS du générique de `mp3`, à partir de `start`, en WAV dans `ref`."""
    ref.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-v", "quiet", "-y", "-ss", str(start), "-t", str(REF_SECONDS), "-i", str(mp3),
         "-ac", "1", "-ar", str(SR), str(ref)],
        check=True,
    )


def find_intro(mp3: Path, ref: Path) -> Optional[float]:
    """Position (en secondes) du générique dans les premières minutes de `mp3`, ou None."""
    score, pos = best_match(mp3, ref)
    return pos if score >= THRESHOLD else None


def best_match(mp3: Path, ref: Path) -> tuple:
    """(score de corrélation, position en secondes) du passage le plus proche du générique."""
    ref_feat = _features(_decode(ref, duration=REF_SECONDS))
    L = len(ref_feat)
    a = (ref_feat - ref_feat.mean()) / (ref_feat.std() + 1e-9)
    samples = _decode(mp3)
    best_score, best_pos = -1.0, 0.0
    # Décalé d'une demi-trame, le même passage ne score plus que ~0,75 : on essaie plusieurs
    # calages de la grille de trames, tous les 10 ms.
    phases = 5
    for phase in range(phases):
        offset = phase * HOP // phases
        feat = _features(samples[offset:])
        if len(feat) < L:
            break
        windows = np.lib.stride_tricks.sliding_window_view(feat, (L, feat.shape[1]))[:, 0]
        mean = windows.mean(axis=(1, 2), keepdims=True)
        std = windows.std(axis=(1, 2), keepdims=True) + 1e-9
        scores = (((windows - mean) / std) * a).mean(axis=(1, 2))
        i = int(scores.argmax())
        if scores[i] > best_score:
            best_score, best_pos = float(scores[i]), (i * HOP + offset) / SR
    return best_score, best_pos


def _checked(mp3: Path, rid: str) -> bool:
    try:
        tags = ID3(mp3)
    except Exception:
        return False
    frame = tags.get(f"TXXX:{TAG}")
    return frame is not None and str(frame.text[0]).startswith(rid)


def _mark(mp3: Path, value: str) -> None:
    tags = ID3(mp3)
    tags.add(TXXX(encoding=3, desc=TAG, text=[value]))
    tags.save(mp3)


def trim_file(mp3: Path, start: float) -> None:
    """Coupe les `start` premières secondes, sans réencoder, en gardant les tags ID3."""
    tags = ID3(mp3)
    tmp = mp3.with_name(f"_trim_{mp3.name}")
    subprocess.run(
        ["ffmpeg", "-v", "quiet", "-y", "-ss", f"{start:.2f}", "-i", str(mp3),
         "-map", "0:a", "-c:a", "copy", "-map_metadata", "-1", str(tmp)],
        check=True,
    )
    tags.save(tmp)
    tmp.replace(mp3)


def trim_folder(folder: Path, ref: Path, indent: str = "  ") -> int:
    """Coupe ce qui précède le générique dans chaque MP3 pas encore examiné avec cette
    référence. Renvoie le nombre de fichiers coupés. Un MP3 où le générique est introuvable
    n'est pas touché, et signalé une seule fois."""
    rid = ref_id(ref)
    trimmed, missing = 0, []
    for mp3 in sorted(folder.glob("*.mp3")):
        if _checked(mp3, rid):
            continue
        start = find_intro(mp3, ref)
        if start is None:
            missing.append(mp3.name)
            _mark(mp3, f"{rid} introuvable")
            continue
        if start - MARGIN >= 0.5:
            trim_file(mp3, start - MARGIN)
            trimmed += 1
            print(f"{indent}✂ {start - MARGIN:.1f} s coupées : {mp3.name}")
        _mark(mp3, f"{rid} {start:.1f}")
    if missing:
        print(f"{indent}⚠ générique introuvable, épisode laissé intact : {', '.join(missing)}")
    return trimmed
