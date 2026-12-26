"""Catálogo ficticio para probar la web: genera 24 relojes y sus dibujos en SVG."""
import math
import os

MARCAS = {  # marca: (país, color de esfera, color de acento)
    "Meridiano": ("España", "#0f2a24", "#e8dcc0"),
    "Cierzo": ("España", "#e9e4d8", "#a63d2a"),
    "Fjordur": ("Noruega", "#16233f", "#c9d6e6"),
    "Alba Nera": ("Italia", "#161514", "#d9b36c"),
}
MODELOS = [  # modelo, mecanismo, material, factor de precio
    ("Horizonte 38", "Automático", "Acero", 1.0), ("Duna", "Cuarzo", "Titanio", 0.45),
    ("Regata Crono", "Automático", "Acero", 1.9), ("Vigía GMT", "Automático", "Titanio", 2.6),
    ("Clásico Manual", "Manual", "Oro rosa", 5.2), ("Eclipse Fase Lunar", "Manual", "Platino", 13.5),
]
BASE = {"Meridiano": 4200, "Cierzo": 2900, "Fjordur": 3600, "Alba Nera": 6100}
CAJA = {"Acero": "#b9bdc1", "Titanio": "#8a8d90", "Oro rosa": "#c98f72", "Platino": "#d9dcde"}


def dibujar(ruta, esfera, acento, caja, variante):
    p = lambda r, g: (200 + r * math.sin(math.radians(g)), 200 - r * math.cos(math.radians(g)))
    marcas = ""
    for i in range(60):
        hora = i % 5 == 0
        (x1, y1), (x2, y2) = p(128, i * 6), p((104 if variante != 4 else 112) if hora else 122, i * 6)
        marcas += f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{acento}" stroke-width="{(7 if variante in (0, 3) else 3) if hora else 1.2}"/>'
    extra = ""
    if variante == 2:
        extra = "".join(f'<circle cx="{x}" cy="{y}" r="27" fill="none" stroke="{acento}" stroke-width="2"/><path d="M{x} {y}l9 -16" stroke="{acento}" stroke-width="2.5"/>' for x, y in ((148, 200), (252, 200), (200, 252)))
    if variante == 3:
        x, y = p(98, 250)
        extra = f'<path d="M200 200L{x:.1f} {y:.1f}" stroke="#e2542d" stroke-width="4"/><circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="#e2542d"/>'
    if variante == 5:
        extra = f'<circle cx="200" cy="252" r="32" fill="#0b1026"/><circle cx="206" cy="250" r="20" fill="#f3e9c9"/><circle cx="217" cy="245" r="18" fill="#0b1026"/><circle cx="200" cy="252" r="32" fill="none" stroke="{acento}" stroke-width="2"/>'
    if variante == 1:
        extra = f'<rect x="288" y="188" width="24" height="22" fill="#f6f2e8"/><text x="300" y="205" font-family="Arial" font-size="15" text-anchor="middle" fill="#222">26</text>'
    (hx, hy), (mx, my) = p(68, 304), p(102, 54)
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 400"><path d="M146 -4h108l14 86H132zM132 318h136l-14 86H146z" fill="#3b2f28"/><rect x="352" y="186" width="20" height="28" rx="4" fill="{caja}"/><circle cx="200" cy="200" r="156" fill="{caja}"/><circle cx="200" cy="200" r="142" fill="#0000" stroke="#0003" stroke-width="3"/><circle cx="200" cy="200" r="136" fill="{esfera}"/>{marcas}{extra}<path d="M200 200L{hx:.1f} {hy:.1f}" stroke="{acento}" stroke-width="9" stroke-linecap="round"/><path d="M200 200L{mx:.1f} {my:.1f}" stroke="{acento}" stroke-width="5" stroke-linecap="round"/><circle cx="200" cy="200" r="8" fill="{acento}"/></svg>'''
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(svg)


def catalogo():
    destino = os.path.join(os.path.dirname(__file__), "static", "img")
    os.makedirs(destino, exist_ok=True)
    relojes = []
    for marca, (pais, esfera, acento) in MARCAS.items():
        for v, (modelo, mecanismo, material, factor) in enumerate(MODELOS):
            nombre = f"{marca.lower().replace(' ', '-')}-{v + 1}.svg"
            dibujar(os.path.join(destino, nombre), esfera, acento, CAJA[material], v)
            relojes.append({
                "brand": marca, "product_name_detail": modelo, "name": modelo, "pais_marca": pais,
                "mecanismo": mecanismo, "material_caja": material,
                "price": float(round(BASE[marca] * factor, -1)), "imagen": f"/static/img/{nombre}",
            })
    return relojes


if __name__ == "__main__":
    from pymongo import MongoClient

    client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
    coll = client[os.getenv("DB_NAME", "luxury_watches_db")][os.getenv("COLL_NAME", "watches")]
    datos = catalogo()
    coll.delete_many({})
    coll.insert_many(datos)
    print(f"{len(datos)} relojes ficticios cargados")
