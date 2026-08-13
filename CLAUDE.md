# Telmi Pack Generator

## Contexte projet

Cyril a une boîte à histoire **Telmi** (conteuse open source pour enfants, telmi.fr). Ce projet fournit un script Python pour générer automatiquement des packs d'histoires Telmi à partir de fichiers MP3 issus de podcasts.

## Script principal

`generate_pack.py` — prend un dossier de MP3 en entrée et produit un pack Telmi complet (dossier + ZIP).

```bash
python3 generate_pack.py /chemin/vers/dossier_mp3
```

Le script pose deux questions interactivement :
1. **Titre du pack** — suggestion : nom du dossier
2. **Question du menu** — suggestion : "Quelle histoire veux-tu écouter ?" (défaut utilisé si on appuie sur Entrée)

## Ce que le script génère

```
<nom_pack>_pack/
├── title.png          # Couverture du pack — 512×512, sans cartouche
│                      # Utilise title.png du dossier source si présent, sinon ID3 du 1er épisode
├── title.mp3          # TTS du titre du pack
├── metadata.json      # Titre, UUID, image, version, age
├── nodes.json         # Structure de navigation (menu + épisodes)
├── audios/
│   ├── menu.mp3       # TTS de la question du menu ("Quelle histoire veux-tu écouter ?")
│   ├── ep0.mp3        # Contenu épisode 0 (copie du MP3 source)
│   ├── ep0_title.mp3  # TTS du titre épisode 0 (navigation)
│   ├── ep1.mp3
│   └── ep1_title.mp3
└── images/
    ├── menu.png       # Image menu — 640×480, sans cartouche
    ├── ep0.png        # Image épisode 0 — 640×480, pochette ID3 + cartouche titre en bas
    └── ep1.png
<nom_pack>.zip         # ZIP prêt à importer dans Telmi Sync
```

## Images

- **`title.png`** (couverture du pack) : 512×512, image brute sans cartouche
- **`menu.png`** : 640×480, image brute sans cartouche
- **`epN.png`** (épisodes) : 640×480, pochette avec cartouche blanc en bas (~17% hauteur) + titre en Helvetica Bold 32px
- **Fallback** : gris uni si aucune pochette disponible
- Si un fichier `title.png` est présent dans le dossier source (ex: téléchargé par `download_podcast.py`), il est utilisé comme couverture du pack. Sinon, l'image ID3 du premier épisode est utilisée.

## Navigation (nodes.json)

Structure menu avec sélection d'épisode :

1. Démarrage → joue `menu.mp3` (question du menu), autoplay → action `episodes`
2. Action `episodes` → liste les stages `ep0_choice`, `ep1_choice`... (l'utilisateur navigue)
3. Chaque `epN_choice` joue `epN_title.mp3` (titre de l'épisode)
   - OK → joue l'épisode (`epN_content`)
   - HOME → retour au menu (`start`)
4. `epN_content` joue `epN.mp3`, autoplay → liste des épisodes positionnée sur le **suivant** (`index: N+1`)
5. HOME pendant un épisode → liste des épisodes positionnée sur **l'épisode en cours** (`index: N`)
6. HOME depuis le menu → action `end` (quitter le pack)

### Format exact des nodes.json

```json
{
  "startAction": {"action": "start", "index": 0},
  "inventory": [],
  "stages": {
    "menu": {
      "image": "menu.png",
      "audio": "menu.mp3",
      "ok": {"action": "episodes", "index": 0},
      "home": {"action": "end", "index": 0},
      "control": {"ok": true, "home": true, "autoplay": true}
    },
    "ep0_choice": {
      "image": "ep0.png",
      "audio": "ep0_title.mp3",
      "ok": {"action": "play_ep0", "index": 0},
      "home": {"action": "start", "index": 0},
      "control": {"ok": true, "home": true, "autoplay": false}
    },
    "ep0_content": {
      "image": null,
      "audio": "ep0.mp3",
      "ok": {"action": "episodes", "index": 1},
      "home": {"action": "episodes", "index": 0},
      "control": {"ok": true, "home": true, "autoplay": true}
    }
  },
  "actions": {
    "start": [{"stage": "menu"}],
    "episodes": [{"stage": "ep0_choice"}, {"stage": "ep1_choice"}],
    "play_ep0": [{"stage": "ep0_content"}],
    "end": []
  }
}
```

Points clés : `startAction` est un objet `{action, index}`, `ok`/`home` des stages sont des objets séparés (pas dans `control`), `control` ne contient que des booléens, `actions` est un tableau d'objets `{"stage": "..."}`. Les stages de contenu (lecture du MP3) utilisent `"image": null` pour afficher un écran noir. Format découvert en lisant la doc wiki et en inspectant un pack généré par Telmi Sync.

## Format Telmi

- **Audio** : MP3, 44100 Hz, débit constant 64–192 kbps
- **Images scènes** : PNG 640×480 px
- **Images inventaire** : PNG 128×128 px (non utilisé ici)
- **Image couverture** (`title.png`) : PNG 512×512 px
- Les chemins audio dans `nodes.json` sont relatifs à `/audios/`
- Les chemins image dans `nodes.json` sont relatifs à `/images/`
- `title.png` et `title.mp3` sont à la racine du pack

## TTS — Voix Béatrice

Voix utilisée par Telmi Sync, fichier ONNX inclus dans l'application.

- **Moteur** : Piper TTS (`piper-tts` pip)
- **Binaire** : `~/Library/Python/3.9/bin/piper`
- **Modèle** : `piper_models/fr_FR-beatrice.onnx` (copié depuis `/Applications/Telmi Sync.app/Contents/Resources/extraResources/piper/voices/`)
- **Config** : `piper_models/fr_FR-beatrice.onnx.json`
- Conversion WAV → MP3 via `ffmpeg` (44100 Hz, 128k CBR)

Il existe aussi `fr_FR-dantsu.onnx` (voix masculine) dans le même dossier de l'app.

## Métadonnées MP3 utilisées

- `TIT2` → titre de l'épisode (affiché dans le cartouche et lu en TTS)
- `APIC` → pochette de l'épisode

Les fichiers MP3 doivent avoir ces tags ID3 corrects avant d'être passés au script. Le script trie les MP3 par ordre alphabétique — nommer les fichiers avec un préfixe numérique (`01_`, `02_`...) pour garantir l'ordre.

## Dépendances

```bash
pip3 install mutagen Pillow piper-tts gtts
# ffmpeg via homebrew
brew install ffmpeg
```

Versions testées : Python 3.9, mutagen 1.47, Pillow 11.3, piper-tts 1.4.2, ffmpeg 8.1.1

## Script de téléchargement — download_podcast.py

Télécharge tous les épisodes d'un podcast Radio France et les convertit en MP3 avec tags ID3.

```bash
python3 download_podcast.py                   # mode recherche interactif
python3 download_podcast.py <URL>             # URL directe
python3 download_podcast.py <URL> <dossier>   # URL + dossier de sortie personnalisé
```

### API Radio France

- **Base** : `https://api.radiofrance.fr/v1`
- **Headers** : `Accept: application/x.radiofrance.mobileapi+json`, `User-Agent: AppRF`, `x-token: 9ab343ce-cae2-4bdb-90ca-526a3dede870`
- **Recherche** : `GET /stations/search?value={query}&include=show` → `data[].resultItems.{id, title, stationId}`
- **Épisodes** : `GET /shows/{showId}/diffusions?filter%5Bmanifestations%5D%5Bexists%5D=true&include=show&filter%5BstartTime%5D%5Blt%5D={timestamp}` — pagination par date (100 par page), on passe le timestamp du plus ancien épisode de la page précédente
- **Audio** : `GET /manifestations/{id}` → `data.manifestations.{url, type, isDownloadable}` — préférer `type == "complet"`
- **Image** : `GET /services/embed/image/{visual_uuid}?preset=568x568` — utiliser `square_banner` en priorité dans `diffusions.visuals[]`

### Comportement

- Tri antichronologique : épisode le plus récent = `01_`
- Nommage : `{num}_{safe_title}.mp3`
- Dossier de sortie : nom du podcast avec espaces (ex: `Les Zinstrus/`)
- Reprise : détection par titre (insensible au préfixe numérique), renumérotation automatique après ajout
- Couverture du show : téléchargée en `title.png` dans le dossier (utilisée par `generate_pack.py`)
- Conversion : M4A → MP3 128k 44100Hz via ffmpeg, tags ID3 (titre, date, pochette)
- Pagination : `page[number]` boucle indéfiniment → on pagine par `filter[startTime][lt]` + détection de doublons par ID

### Mapping stations

```python
STATIONS = {"1": "France Inter", "2": "France Info", "4": "France Musique",
            "5": "France Culture", "6": "FIP", "7": "Mouv'"}
```

## Fichiers du projet

```
telmi/
├── generate_pack.py          # Génère un pack Telmi depuis un dossier MP3
├── download_podcast.py       # Télécharge les épisodes d'un podcast Radio France
├── piper_models/
│   ├── fr_FR-beatrice.onnx
│   ├── fr_FR-beatrice.onnx.json
│   ├── fr_FR-tom-medium.onnx      # Voix alternative (non utilisée)
│   └── fr_FR-tom-medium.onnx.json
└── CLAUDE.md                 # Ce fichier
```

## Références

- [Telmi](https://telmi.fr) — site officiel
- [Documentation format histoires](https://wiki.telmi.fr/developments/documentation_du_format_des_histoires/) — spec complète du format de pack
- [Telmi Sync GitHub](https://github.com/DantSu/Telmi-Sync) — source de l'application de synchronisation
- [Piper TTS](https://github.com/rhasspy/piper) — moteur TTS utilisé

## Points à valider / améliorations possibles

- Ajouter un paramètre `--age` pour personnaliser la valeur dans `metadata.json`
- Ajouter un paramètre `--description` pour la description du pack
- Permettre de choisir la voix TTS (Béatrice vs Dantsu) en argument
