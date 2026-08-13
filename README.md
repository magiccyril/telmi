# Générateur de packs Telmi

Deux scripts pour créer des packs d'histoires pour ta boîte Telmi à partir de podcasts Radio France.

## Prérequis

À installer une seule fois :

```bash
pip3 install mutagen Pillow piper-tts
brew install ffmpeg
```

---

## Étape 1 — Télécharger un podcast Radio France

```bash
python3 /Users/cyril/Code/telmi/download_podcast.py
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
python3 /Users/cyril/Code/telmi/download_podcast.py https://www.radiofrance.fr/francemusique/podcasts/les-zinstrus
```

---

## Étape 2 — Générer le pack Telmi

```bash
python3 /Users/cyril/Code/telmi/generate_pack.py /chemin/vers/dossier
```

Exemple avec le dossier téléchargé à l'étape 1 :

```bash
python3 /Users/cyril/Code/telmi/generate_pack.py "Les Zinstrus"
```

Le script pose deux questions :

1. **Titre du pack** (Entrée = nom du dossier)
2. **Question du menu** (Entrée = "Quelle histoire veux-tu écouter ?")

**Images générées :**
- Couverture du pack (`title.png`) : 512×512, sans texte — utilise le `title.png` du dossier si présent, sinon la pochette du premier épisode
- Images d'épisodes : 640×480, avec le titre en cartouche blanc en bas

---

## Étape 3 — Importer dans Telmi Sync

1. Ouvre **Telmi Sync**
2. Va dans l'onglet **Bibliothèque**
3. Clique sur **Importer un pack**
4. Sélectionne le fichier `.zip` généré (dans le même dossier que tes MP3)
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
