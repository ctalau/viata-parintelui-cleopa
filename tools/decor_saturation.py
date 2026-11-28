"""Saturația decorurilor pictate (regula seriei: culori vii, care țin copiii atenți).

    python3 tools/decor_saturation.py            # verifică toate decorurile; iese cu 1 sub prag
    python3 tools/decor_saturation.py --fix      # ridică saturația picturilor sub prag, apoi verifică
    python3 tools/decor_saturation.py --fix drum-spre-scoala.png   # doar unele picturi

Măsura este saturația medie HSV a pixelilor opaci. Corecția este o „vibranță” pe nuanțe:
S' = S + w(H)·((1 − (1 − S)^g) − S), cu g ales prin bisecție până la ținta TARGET. Cerul, iarba, frunzișul
și florile (w = 1) se înviorează mult; pământul, lemnul și paiele (portocaliu-gălbui, w ≈ 0,3) puțin,
ca drumul să nu devină portocaliu. Albul, cerul palid și negrul rămân neutre. Nuanța și luminozitatea nu se schimbă;
canalul alfa se păstrează.
După --fix: `npm run assets` (decorurile GLB includ picturile).
"""
from pathlib import Path
import sys

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
BACKGROUNDS = ROOT/"experiments"/"cleopa-painea"/"assets"/"backgrounds"
MINIMUM = 0.68   # pragul regulii
TARGET = 0.72    # ținta corecției (puțin peste prag)
# Texturi care nu sunt decor de scenă: pânza albă a mesei rămâne pânză albă.
EXEMPT = {"masa-si-stergarul.png": "ștergarul alb al mesei (textură, nu decor)",
          "ograda-in-zori.png": "ilustrația de referință a cadrului 2 (nu intră în GLB)"}


def load(path):
    image = Image.open(path)
    rgba = np.asarray(image.convert("RGBA"))
    hsv = np.asarray(image.convert("RGB").convert("HSV")).astype(np.float64)/255
    return image, rgba, hsv, rgba[..., 3] > 0


def saturation(path):
    _, _, hsv, opaque = load(path)
    return float(hsv[..., 1][opaque].mean())


def hue_weight(h):
    """Ponderea vibranței după nuanță (h în 0..1): mică pe ocru și lemn (15°–50°), mare în rest."""
    deg = h*360
    earth = np.clip(1-np.abs(deg-32)/30, 0, 1)
    return 1-0.72*earth


def fix(path):
    image, rgba, hsv, opaque = load(path)
    s = hsv[..., 1]
    if s[opaque].mean() >= MINIMUM:
        return False
    # Pixelii aproape neutri (zidurile albe, cerul palid de lângă soare) nu primesc o nuanță nouă.
    w = hue_weight(hsv[..., 0])*np.clip((s-0.08)/0.22, 0, 1)**2
    boosted = lambda g: s+w*((1-(1-s)**g)-s)
    lo, hi = 1.0, 60.0
    for _ in range(40):
        g = (lo+hi)/2
        if boosted(g)[opaque].mean() < TARGET:
            lo = g
        else:
            hi = g
    hsv = hsv.copy()
    hsv[..., 1] = boosted(hi)
    rgb = Image.fromarray(np.rint(hsv*255).astype(np.uint8), "HSV").convert("RGB")
    if image.mode == "RGBA":
        rgb.putalpha(Image.fromarray(rgba[..., 3]))
    rgb.save(path, optimize=True)
    return True


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    paths = [BACKGROUNDS/a for a in args] or sorted(BACKGROUNDS.glob("*.png"))
    failed = []
    for path in paths:
        if path.name in EXEMPT:
            print(f"· {path.name}: scutit ({EXEMPT[path.name]})")
            continue
        before = saturation(path)
        changed = "--fix" in sys.argv and fix(path)
        after = saturation(path) if changed else before
        ok = after >= MINIMUM
        failed += [] if ok else [path.name]
        note = f"{before:.3f} → {after:.3f}" if changed else f"{after:.3f}"
        print(f"{'✓' if ok else '⚠'} {path.name}: saturația medie {note}")
    print(f"DECOR_FAIL {len(failed)} sub {MINIMUM}" if failed else f"DECOR_OK toate decorurile ≥ {MINIMUM}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
