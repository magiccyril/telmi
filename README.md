# Générateur de packs Telmi

Deux scripts pour créer des packs d'histoires pour ta boîte Telmi à partir de podcasts Radio France.

## Installation

### 1. Cloner le dépôt

```bash
git clone https://github.com/ton-compte/telmi.git
cd telmi
```

### 2. Dépendances système

```bash
brew install ffmpeg
pip3 install mutagen Pillow piper-tts
```

### 3. Modèle de voix Piper (Béatrice)

Le modèle `.onnx` n'est pas inclus dans le dépôt (trop volumineux). Il est fourni avec **Telmi Sync** — copie-le depuis l'application :

```bash
cp "/Applications/Telmi Sync.app/Contents/Resources/extraResources/piper/voices/fr_FR-beatrice.onnx" piper_models/
```

Le fichier de configuration `fr_FR-beatrice.onnx.json` est déjà inclus dans le dépôt.

> Il existe aussi une voix masculine `fr_FR-dantsu.onnx` dans le même dossier si tu veux l'utiliser à la place.

### 4. Vérifier l'installation

```bash
python3 generate_pack.py
# doit afficher : Usage: python3 generate_pack.py <dossier_mp3>

python3 download_podcast.py
# doit afficher : Recherche :
```

---

## Utilisation

### Étape 1 — Télécharger un podcast Radio France

```bash
python3 download_podcast.py
```

Le script te pose deux questions :

1. **Un mot-clé** de recherche (ex: `zinstrus`, `classique`, `maison`)
2. **Le numéro** du podcast dans la liste de résultats

```
Recherche : zinstrus

  1. Les Zinstrus  (France Musique)
  2. Balance l'instru   (Station 2005)
  3. L'intrus de l'actu  (France Info)

Choix [1] :
```

Les épisodes sont téléchargés dans un dossier portant le nom du podcast (ex: `Les Zinstrus/`), triés du plus récent au plus ancien (`01_`, `02_`...).

Un fichier `title.png` (couverture du podcast) est aussi téléchargé dans le dossier — il sera utilisé automatiquement par `generate_pack.py`.

**Si tu relances le script**, les épisodes déjà présents sont ignorés. Seuls les nouveaux sont téléchargés et les fichiers sont renumérotés pour maintenir l'ordre.

Tu peux aussi passer l'URL directement :

```bash
python3 download_podcast.py https://www.radiofrance.fr/francemusique/podcasts/les-zinstrus
```

---

### Étape 2 — Générer le pack Telmi

```bash
python3 generate_pack.py "Les Zinstrus"
```

Le script pose deux questions :

1. **Titre du pack** (Entrée = nom du dossier)
2. **Question du menu** (Entrée = "Quelle histoire veux-tu écouter ?")

**Images générées :**
- Couverture du pack (`title.png`) : 512×512, sans texte — utilise le `title.png` du dossier si présent, sinon la pochette du premier épisode
- Images d'épisodes : 640×480, avec le titre en cartouche blanc en bas

Le pack est généré dans un dossier `<nom>_pack/` et zippé en `<nom>.zip` dans le même répertoire.

---

### Étape 3 — Importer dans Telmi Sync

1. Ouvre **Telmi Sync**
2. Va dans l'onglet **Bibliothèque**
3. Clique sur **Importer un pack**
4. Sélectionne le fichier `.zip` généré
5. Synchronise avec ta boîte Telmi

---

## Navigation sur la boîte

Une fois le pack chargé :

- **Démarrage** → la question du menu est annoncée
- **OK** → accède à la liste des épisodes
- **Naviguer** → chaque épisode est annoncé à voix haute
- **OK sur un épisode** → lance l'écoute (écran noir)
- **Fin d'un épisode** → retour à la liste positionnée sur l'épisode suivant
- **HOME pendant l'écoute** → retour à la liste positionnée sur l'épisode en cours
- **HOME depuis la liste** → menu principal
- **HOME depuis le menu** → quitte le pack
