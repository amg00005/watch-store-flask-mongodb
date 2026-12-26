"""Crea la versión en inglés de la demo a partir de docs/ y del diccionario en.json."""
import json
import re
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
D = json.loads((Path(__file__).parent / "en.json").read_text(encoding="utf-8"))
TEXTOS, JS = D["textos"], D["js"]
faltan = set()


def tr(texto):
    limpio = " ".join(texto.split())
    if limpio in TEXTOS:
        i = len(texto) - len(texto.lstrip())
        j = len(texto.rstrip())
        return texto[:i] + TEXTOS[limpio] + texto[j:]
    if re.search("[A-Za-zÀ-ÿ]{2}", limpio):
        faltan.add(limpio)
    return texto


def traducir(html):
    trozos = re.split(r"(<script.*?</script>|<style.*?</style>)", html, flags=re.S)
    for n, t in enumerate(trozos):
        if t.startswith("<script"):
            for a, b in JS.items():
                t = t.replace(a, b)
        elif not t.startswith("<style"):
            t = re.sub(r">([^<]+)<", lambda m: ">" + tr(m[1]) + "<", ">" + t + "<")[1:-1]
            t = re.sub(r'(placeholder|alt|title|aria-label)="([^"]+)"', lambda m: f'{m[1]}="{tr(m[2])}"', t)
        trozos[n] = t
    return "".join(trozos).replace('<html lang="es">', '<html lang="en">')


def boton(html, destino, texto, idioma):
    enlace = (f'<a id="idioma" href="{destino}" lang="{idioma}" style="position:fixed;right:16px;bottom:72px;z-index:2000;'
              f'background:#fff;color:#111;border:2px solid #111;padding:.5rem .9rem;font:600 15px sans-serif;text-decoration:none">{texto}</a>')
    html = re.sub(r'<a id="idioma".*?</a>', "", html, flags=re.S)
    return html.replace("</body>", enlace + "</body>")


shutil.rmtree(DOCS / "en", ignore_errors=True)
(DOCS / "en").mkdir()
for p in sorted(DOCS.glob("*.html")):
    es = p.read_text(encoding="utf-8")
    es = re.sub(r'<a id="idioma".*?</a>', "", es, flags=re.S)
    en = traducir(es).replace('"static/', '"../static/').replace("'static/", "'../static/")
    (DOCS / "en" / p.name).write_text(boton(en, "../" + p.name, "Español", "es"), encoding="utf-8")
    p.write_text(boton(es, "en/" + p.name, "English", "en"), encoding="utf-8")
print("Versión en inglés creada en docs/en/")
if faltan:
    print("Sin traducir (nombres propios o textos nuevos):", sorted(faltan))
