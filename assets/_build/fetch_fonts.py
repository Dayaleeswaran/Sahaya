"""Downloads the SIL OFL fonts build.py needs into assets/_build/fonts/."""
import os, urllib.request

BASE = "https://github.com/google/fonts/raw/main/ofl/"
FILES = {
    "Montserrat.ttf": "montserrat/Montserrat%5Bwght%5D.ttf",
    "NotoSinhala.ttf": "notosanssinhala/NotoSansSinhala%5Bwdth,wght%5D.ttf",
    "NotoTamil.ttf": "notosanstamil/NotoSansTamil%5Bwdth,wght%5D.ttf",
    "JetBrainsMono.ttf": "jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf",
}
dst = os.path.join(os.path.dirname(__file__), "fonts")
os.makedirs(dst, exist_ok=True)
for name, path in FILES.items():
    out = os.path.join(dst, name)
    if not os.path.exists(out):
        print("downloading", name)
        urllib.request.urlretrieve(BASE + path, out)
print("fonts ready in", dst)
