"""Genera en docs/ una copia estática de la web para GitHub Pages, sin servidor ni base de datos.

Necesita: pip install mongomock
"""
import os
import re
import shutil
import sys

import mongomock
import pymongo

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "app"))
os.environ["PAGE_SIZE"] = "100"
pymongo.MongoClient = mongomock.MongoClient

import app as web  # noqa: E402
import demo_data  # noqa: E402

web.coll.insert_many(demo_data.catalogo())
PAGINAS = {"/": "index", "/search": "catalogo", "/subastas": "subastas", "/stats": "estadisticas",
           "/tasacion-y-compra": "tasacion", "/nosotros": "nosotros", "/contacto": "contacto",
           "/login": "login", "/register": "registro", "/cart": "cesta"}
DEMO_JS = """<script>
document.querySelectorAll("form[method=post i]").forEach(f => { f.removeAttribute("onsubmit"); f.addEventListener("submit", e => { e.preventDefault(); aviso("Demo: no se envía ningún dato"); }); });
document.querySelectorAll('a[href="#cesta"]').forEach(a => a.addEventListener("click", e => { e.preventDefault(); aviso("Añadido a la cesta (demo)"); }));
const piezas = document.querySelectorAll(".pieza");
if (piezas.length) {
  const q = new URLSearchParams(location.search), v = k => (q.get(k) || "").toLowerCase();
  let n = 0;
  piezas.forEach(p => {
    const d = p.dataset, ok = ["brand", "mechanism", "material"].every(k => !v(k) || d[k].toLowerCase() === v(k)) && (!v("min_price") || +d.price >= +v("min_price")) && (!v("max_price") || +d.price <= +v("max_price"));
    p.hidden = !ok; n += ok;
  });
  document.getElementById("total").textContent = n;
  for (const [k, x] of q) document.querySelectorAll(`[name="${k}"]`).forEach(e => { if (e.type === "radio") e.checked = e.value === x; else e.value = x; });
}
</script></body>"""

docs = os.path.join(RAIZ, "docs")
shutil.rmtree(docs, ignore_errors=True)
shutil.copytree(os.path.join(RAIZ, "app", "static"), os.path.join(docs, "static"))
open(os.path.join(docs, ".nojekyll"), "w").close()
cliente = web.app.test_client()
for ruta, nombre in PAGINAS.items():
    r = cliente.get(ruta)
    assert r.status_code == 200, (ruta, r.status_code)
    h = r.get_data(as_text=True)
    h = re.sub(r'(href)="/add[_-]to[_-]cart/[^"]*"', r'\1="#cesta"', h)
    h = re.sub(r'(src|href)="/static/', r'\1="static/', h).replace("'/static/", "'static/")
    for otra, destino in sorted(PAGINAS.items(), key=lambda x: -len(x[0])):
        h = re.sub(rf'(href|action)="{re.escape(otra)}(\?[^"]*)?"', lambda m: f'{m[1]}="{destino}.html{m[2] or ""}"', h)
    with open(os.path.join(docs, nombre + ".html"), "w", encoding="utf-8") as f:
        f.write(h.replace("</body>", DEMO_JS))
print("Demo creada en docs/")
