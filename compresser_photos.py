#!/usr/bin/env python3
"""
Compresse des photos pour le site Argentik Travel, sans jamais toucher aux originaux.

Les originaux (scans en pleine résolution) restent dans le dossier SOURCE.
Les versions web sont écrites dans le dossier DESTINATION :
- redimensionnées à 2200px max sur le grand côté (net sur écran Retina, galerie de 1100px)
- JPEG progressif qualité 82, métadonnées retirées, rotation EXIF appliquée
- optionnellement une copie WebP à côté (--webp)

Usage :
    python3 compresser_photos.py SOURCE DESTINATION [options]

Exemples :
    # Nouvelle galerie : renomme en l001.jpg / p001.jpg comme les autres dossiers du site
    python3 compresser_photos.py Originaux/Nouvelle-Zelande Photos/Nouvelle-Zelande --renommer

    # Garder les noms d'origine et produire aussi des .webp
    python3 compresser_photos.py ~/Desktop/scans Photos/Japon --webp

Options :
    --renommer      nomme les fichiers l001, l002... (paysage) et p001, p002... (portrait),
                    dans l'ordre alphabétique des originaux
    --max PX        taille max du grand côté en pixels (défaut : 2200)
    --qualite Q     qualité JPEG de 1 à 95 (défaut : 82)
    --webp          écrit aussi une version .webp de chaque photo
    --forcer        recompresse même si la version web existe déjà et est à jour
"""

import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageOps
except ImportError:
    sys.exit("Pillow est nécessaire : python3 -m pip install Pillow")

EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"}


def lister_photos(source: Path):
    return sorted(
        (p for p in source.iterdir() if p.is_file() and p.suffix.lower() in EXTS and not p.name.startswith(".")),
        key=lambda p: p.name.lower(),
    )


def ouvrir(src: Path) -> Image.Image:
    img = Image.open(src)
    img = ImageOps.exif_transpose(img)  # applique la rotation EXIF pour que l'image soit droite
    if img.mode != "RGB":
        img = img.convert("RGB")
    return img


def redimensionner(img: Image.Image, max_px: int) -> Image.Image:
    w, h = img.size
    if max(w, h) <= max_px:
        return img
    scale = max_px / max(w, h)
    return img.resize((round(w * scale), round(h * scale)), Image.LANCZOS)


def a_jour(src: Path, dst: Path) -> bool:
    return dst.exists() and dst.stat().st_mtime >= src.stat().st_mtime


def main():
    parser = argparse.ArgumentParser(description="Compresse des photos pour le web sans modifier les originaux.")
    parser.add_argument("source", type=Path, help="dossier des originaux (jamais modifié)")
    parser.add_argument("destination", type=Path, help="dossier où écrire les versions web")
    parser.add_argument("--renommer", action="store_true", help="nomme en l001/p001 selon l'orientation")
    parser.add_argument("--max", type=int, default=2200, help="grand côté max en pixels (défaut 2200)")
    parser.add_argument("--qualite", type=int, default=82, help="qualité JPEG 1-95 (défaut 82)")
    parser.add_argument("--webp", action="store_true", help="écrit aussi une version .webp")
    parser.add_argument("--forcer", action="store_true", help="recompresse même les photos déjà à jour")
    args = parser.parse_args()

    source = args.source.expanduser().resolve()
    dest = args.destination.expanduser().resolve()
    if not source.is_dir():
        sys.exit(f"Dossier source introuvable : {source}")
    if dest == source:
        sys.exit("La destination doit être différente de la source, pour ne pas écraser les originaux.")

    photos = lister_photos(source)
    if not photos:
        sys.exit(f"Aucune photo trouvée dans {source}")
    dest.mkdir(parents=True, exist_ok=True)

    compteurs = {"l": 0, "p": 0}
    avant_total = apres_total = faites = ignorees = erreurs = 0

    for src in photos:
        try:
            if args.renommer:
                with Image.open(src) as im:
                    w, h = ImageOps.exif_transpose(im).size
                orient = "p" if h > w else "l"
                compteurs[orient] += 1
                nom = f"{orient}{compteurs[orient]:03d}"
            else:
                nom = src.stem
            dst = dest / f"{nom}.jpg"

            if not args.forcer and a_jour(src, dst):
                ignorees += 1
                continue

            img = redimensionner(ouvrir(src), args.max)
            img.save(dst, "JPEG", quality=args.qualite, optimize=True, progressive=True)
            if args.webp:
                img.save(dst.with_suffix(".webp"), "WEBP", quality=args.qualite - 2, method=6)

            avant, apres = src.stat().st_size, dst.stat().st_size
            avant_total += avant
            apres_total += apres
            faites += 1
            print(f"✓ {src.name} → {dst.name}  {avant // 1024} Ko → {apres // 1024} Ko")
        except Exception as e:
            erreurs += 1
            print(f"✗ {src.name}  ERREUR : {e}")

    print("\n" + "─" * 50)
    print(f"Compressées : {faites}  |  Déjà à jour : {ignorees}  |  Erreurs : {erreurs}")
    if faites:
        print(f"Poids : {avant_total / 1e6:.0f} Mo → {apres_total / 1e6:.0f} Mo "
              f"(-{(1 - apres_total / avant_total) * 100:.0f} %)")
    print(f"Versions web dans : {dest}")


if __name__ == "__main__":
    main()
