from flask import (
    Flask, render_template, request, url_for,
    redirect, session, g, jsonify
)
from pymongo import MongoClient
from bson import ObjectId
from dotenv import load_dotenv
from datetime import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import os
import re

# --- Configuración general ---
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev-secret")

# Configuración por defecto apuntando a tu CSV importado
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("DB_NAME", "luxury_watches_db")
COLL_NAME = os.getenv("COLL_NAME", "watches")
USERS_COLL = os.getenv("USERS_COLL", "users")
PAGE_SIZE = int(os.getenv("PAGE_SIZE", "20"))

client = MongoClient(MONGO_URI)
db = client[DB_NAME]
coll = db[COLL_NAME]
users_coll = db[USERS_COLL]

# ----------------- Destacados fijos -----------------
def _parse_featured_ids_from_env():
    raw = os.getenv("FEATURED_IDS", "").strip()
    if not raw:
        return []
    ids = []
    for token in raw.split(","):
        t = token.strip()
        if not t:
            continue
        try:
            ids.append(ObjectId(t))
        except Exception:
            pass
    return ids

def _ensure_featured_ids():
    if app.config.get("FEATURED_IDS"):
        return
    ids = _parse_featured_ids_from_env()
    if ids:
        app.config["FEATURED_IDS"] = ids
        return
    docs = list(
        coll.find({}, {"_id": 1})
            .sort([("price", -1), ("_id", 1)])
            .limit(8)
    )
    app.config["FEATURED_IDS"] = [d["_id"] for d in docs]

def _get_featured_docs():
    _ensure_featured_ids()
    ids = app.config.get("FEATURED_IDS", [])
    if not ids:
        return []
    docs = list(coll.find({"_id": {"$in": ids}}))
    order = {str(_id): pos for pos, _id in enumerate(ids)}
    docs.sort(key=lambda d: order.get(str(d["_id"]), 10**9))
    return docs

# ----------------- Filtro de dinero -----------------
@app.template_filter("money")
def money(value):
    try:
        value = float(value)
        formatted = f"{value:,.2f}"              
        formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
        return f"{formatted}€"                   
    except (ValueError, TypeError):
        return "—"

# ====================================================
#                  AUTENTICACIÓN
# ====================================================

# --- helpers de usuario ---
def get_current_user():
    """Devuelve el usuario logueado (dict) o None."""
    uid = session.get("user_id")
    if not uid:
        return None
    try:
        user = users_coll.find_one({"_id": ObjectId(uid)})
    except Exception:
        user = None
    return user

@app.before_request
def load_logged_in_user():
    g.user = get_current_user()

@app.context_processor
def inject_globals():
    # contador de cesta
    cart = session.get("cart", {})
    if isinstance(cart, dict):
        cart_count = sum(cart.values())
    elif isinstance(cart, list):
        cart_count = len(cart)
    else:
        cart_count = 0

    user = getattr(g, "user", None)
    role = user.get("role") if user else None
    is_admin = role in ("admin", "super")

    return {
        "current_user": user,
        "is_admin": is_admin,
        "cart_count": cart_count,
    }

# --- decoradores ---
def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not g.user:
            next_url = request.path
            return redirect(url_for("login", next=next_url))
        return f(*args, **kwargs)
    return wrapper

def roles_required(*roles):
    def decorator(f):
        @wraps(f)
        @login_required
        def wrapper(*args, **kwargs):
            user = g.user
            if not user or user.get("role") not in roles:
                return render_template(
                    "auth_forbidden.html",
                    title="Acceso restringido"
                ), 403
            return f(*args, **kwargs)
        return wrapper
    return decorator

# --- registro ---
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nombre = (request.form.get("nombre") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = (request.form.get("password") or "").strip()
        password2 = (request.form.get("password2") or "").strip()

        error = None

        if not nombre or not email or not password:
            error = "Todos los campos son obligatorios."
        elif "@" not in email:
            error = "El email no es válido."
        elif password != password2:
            error = "Las contraseñas no coinciden."
        elif users_coll.find_one({"email": email}):
            error = "Ya existe un usuario con ese email."

        if error:
            return render_template(
                "register.html",
                error=error,
                nombre=nombre,
                email=email,
                title="Registro"
            )

        # Rol: el primer usuario de la BD será 'super', el resto 'user'
        total_users = users_coll.count_documents({})
        role = "super" if total_users == 0 else "user"

        user_doc = {
            "nombre": nombre,
            "email": email,
            "password_hash": generate_password_hash(password),
            "role": role,
            "created_at": datetime.utcnow(),
        }
        users_coll.insert_one(user_doc)
        return redirect(url_for("login", registered=1))

    return render_template("register.html", title="Registro")

# --- login ---
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = (request.form.get("password") or "").strip()
        next_url = request.args.get("next") or url_for("home")

        user = users_coll.find_one({"email": email})
        error = None

        if not user or not check_password_hash(user.get("password_hash", ""), password):
            error = "Email o contraseña incorrectos."
        else:
            # login OK
            session["user_id"] = str(user["_id"])
            session["user_role"] = user.get("role", "user")
            return redirect(next_url)

        return render_template("login.html", error=error, email=email, title="Acceso")

    # GET
    return render_template("login.html", title="Acceso")

# --- logout ---
@app.route("/logout")
@login_required
def logout():
    session.pop("user_id", None)
    session.pop("user_role", None)
    return redirect(url_for("home"))

# --- zona privada usuario ---
@app.route("/perfil")
@login_required
def perfil():
    return render_template("perfil.html", title="Mi cuenta")

# --- zona admin/super ---
@app.route("/admin")
@roles_required("admin", "super")
def admin_panel():
    last_users = list(
        users_coll.find({}, {"password_hash": 0})
                  .sort("created_at", -1)
                  .limit(20)
    )
    return render_template(
        "admin.html",
        users=last_users,
        title="Panel administrador"
    )

# ====================================================
#                  RESTO DE LA WEB
# ====================================================

# ----------------- CARRITO (helpers) -----------------
def _cart_get():
    """Carrito en sesión como dict {watch_id: qty}."""
    cart = session.get("cart", {})
    if isinstance(cart, list):
        cart = {wid: cart.count(wid) for wid in cart}
        session["cart"] = cart
        session.modified = True
    elif not isinstance(cart, dict):
        cart = {}
        session["cart"] = cart
        session.modified = True
    return cart

def _cart_set(cart: dict):
    session["cart"] = {k: v for k, v in cart.items() if v > 0}
    session.modified = True

def _cart_items_summary():
    """Devuelve (items, subtotal, iva, total) mapeando los campos del CSV."""
    cart = _cart_get()
    items, subtotal = [], 0.0
    for sid, qty in cart.items():
        try:
            w = coll.find_one({"_id": ObjectId(sid)})
        except Exception:
            w = None
        if not w:
            continue
            
        # --- MAPEO DE CAMPOS DEL CSV PARA EL CARRITO ---
        # Si no encuentra 'price', intenta convertir 'price' o pone 0
        try:
            price = float(w.get("price") or 0)
        except:
            price = 0.0
            
        line_total = price * qty
        subtotal += line_total
        
        items.append({
            "sid": sid,
            "brand": w.get("brand") or "Sin marca",
            "name": w.get("product_name_detail") or w.get("name") or "Sin nombre",
            "price": price,
            "image": w.get("imagen") or "/static/img/no-image.svg",
            "url": w.get("url"),
            "qty": qty,
            "line_total": round(line_total, 2),
        })
        # -----------------------------------------------

    iva = round(subtotal * 0.21, 2)
    total = round(subtotal + iva, 2)
    subtotal = round(subtotal, 2)
    return items, subtotal, iva, total

# ----------------- Rutas principales -----------------

@app.route("/")
def home():
    featured = _get_featured_docs()
    
    # ==== NORMALIZACIÓN DE DATOS PARA LA VISTA (HOME) ====
    # Esto asegura que el HTML reciba 'name', 'price', 'image' 
    # aunque en la base de datos se llamen 'product_name_detail', etc.
    processed_featured = []
    for d in featured:
        # Creamos una copia limpia para enviar a la plantilla
        d["sid"] = str(d["_id"])
        d["name"] = d.get("product_name_detail") or d.get("name") or "Sin nombre"
        d["brand"] = d.get("brand") or "Desconocida"
        d["price"] = d.get("price") or 0
        d["image"] = d.get("imagen") or "/static/img/no-image.svg"
        processed_featured.append(d)
    # ======================================================
    
    return render_template("index.html", featured=processed_featured, title="Inicio")

@app.route("/subastas", methods=["GET", "POST"])
def subastas():
    info = None
    error = None
    if request.method == "POST":
        data = {
            "nombre": (request.form.get("nombre") or "").strip(),
            "email": (request.form.get("email") or "").strip(),
            "marcas": (request.form.get("marcas") or "").strip(),
            "created_at": datetime.utcnow(),
        }
        if data["email"]:
            try:
                db["leads_subastas"].insert_one(data)
                info = "¡Te avisaremos de las próximas subastas!"
            except Exception as e:
                error = f"No se pudo guardar tu solicitud: {e}"
        else:
            error = "El email es obligatorio."

    auctions = [
        {
            "titulo": "Subasta Vintage — Marzo",
            "fecha": "15/03/2027",
            "lote": 48,
            "estado": "Próxima",
            "datetime_iso": "2027-03-15T20:00:00"
        },
        {
            "titulo": "Sport Icons — Mayo",
            "fecha": "20/05/2027",
            "lote": 32,
            "estado": "Programada",
            "datetime_iso": "2027-05-20T19:30:00"
        },
    ]

    return render_template(
        "subastas.html",
        auctions=auctions,
        info=info,
        error=error,
        title="Subastas"
    )

@app.route("/tasacion-y-compra", methods=["GET", "POST"])
def tasacion_y_compra():
    if request.method == "POST":
        if (request.form.get("website") or "").strip():
            return render_template("tasacion_error.html",
                                   error="Detección anti-spam.",
                                   title="Error"), 400

        nombre  = (request.form.get("nombre") or "").strip()
        email   = (request.form.get("email") or "").strip()
        telefono= (request.form.get("telefono") or "").strip()
        marca   = (request.form.get("marca") or "").strip()
        modelo  = (request.form.get("modelo") or "").strip()
        ano     = (request.form.get("ano") or "").strip()
        estado  = (request.form.get("estado") or "").strip()
        precio_deseado = (request.form.get("precio_deseado") or "").strip()
        descripcion    = (request.form.get("descripcion") or "").strip()

        if not nombre or not email or not marca or not modelo:
            return render_template("tasacion_error.html",
                                   error="Faltan campos obligatorios.",
                                   title="Error"), 400
        if "@" not in email:
            return render_template("tasacion_error.html",
                                   error="Email no válido.",
                                   title="Error"), 400

        data = {
            "nombre": nombre,
            "email": email,
            "telefono": telefono,
            "marca": marca,
            "modelo": modelo,
            "ano": ano,
            "estado": estado,
            "precio_deseado": precio_deseado,
            "descripcion": descripcion,
            "creado_en": datetime.utcnow(),
            "origen": "web"
        }

        try:
            db["leads_tasacion"].insert_one(data)
            return render_template("tasacion_gracias.html", nombre=nombre, title="Gracias")
        except Exception as e:
            return render_template("tasacion_error.html", error=str(e), title="Error"), 500

    return render_template("tasacion.html", title="Tasación y compra")

# ----------------- Búsqueda / Relojes -----------------
@app.route("/search", methods=["GET"])
def search():
    # Obtener parámetros de la URL
    brand = (request.args.get("brand", "") or "").strip()
    country = (request.args.get("country", "") or "").strip()
    mechanism = (request.args.get("mechanism", "") or "").strip()
    material = (request.args.get("material", "") or "").strip()
    min_price = (request.args.get("min_price", "") or "").strip()
    max_price = (request.args.get("max_price", "") or "").strip()
    page = int(request.args.get("page", 1))

# --- MAPEO DE FILTROS A COLUMNAS DEL CSV ---
    q = {}
    if brand:
        q["brand"] = {"$regex": brand, "$options": "i"}
    if country:
        # Tu CSV usa 'pais_marca' en lugar de 'brand_country'
        q["pais_marca"] = {"$regex": country, "$options": "i"}
    if mechanism:
        # Tu CSV usa 'mecanismo'
        q["mecanismo"] = {"$regex": mechanism, "$options": "i"}
    if material:
        # Tu CSV usa 'material_caja'
        q["material_caja"] = {"$regex": material, "$options": "i"}

    # =======================================================
    # NUEVO: EXCLUIR RELOJES CON IMÁGENES FEAS O PROHIBIDAS
    # =======================================================
    # 1. Lista de palabras que indican que la imagen es mala
    banned_patterns = [
        "prohibited", "forbidden", "blocked", "placeholder",
        "no-image", "noimage", "image-not-available",
        "no disponible", "not available", "sin imagen", "access denied"
    ]
    
    # 2. La consulta a Mongo dice:
    # - La imagen debe existir ($exists: True)
    # - No puede estar vacía ni ser nula ($nin: [None, ""])
    # - La URL NO puede contener ninguna de las palabras prohibidas ($not: {$regex...})
    q["imagen"] = {
        "$exists": True,
        "$nin": [None, ""],
        "$not": re.compile("|".join(banned_patterns), re.IGNORECASE)
    }
    # =======================================================
    # Filtro de precio
    if min_price or max_price:
        price_filter = {}
        if min_price:
            try: price_filter["$gte"] = float(min_price)
            except: pass
        if max_price:
            try: price_filter["$lte"] = float(max_price)
            except: pass
        if price_filter:
            q["price"] = price_filter

    # Consulta y paginación
    total = coll.count_documents(q)
    cursor = (coll.find(q)
                .sort("price", 1)
                .skip((page - 1) * PAGE_SIZE)
                .limit(PAGE_SIZE))
    
    # Procesar resultados para la vista
    items = []
    for d in cursor:
        d["sid"] = str(d["_id"])
        # Normalizamos nombres para el HTML
        d["name"] = d.get("product_name_detail") or d.get("name") or "Sin nombre"
        d["image"] = d.get("imagen") or "/static/img/no-image.svg"
        items.append(d)

    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)

    # Listas para los filtros del sidebar (Usando nombres del CSV)
    brands = sorted([b for b in coll.distinct("brand") if b])
    countries = sorted([c for c in coll.distinct("pais_marca") if c]) # pais_marca
    mechanisms = sorted([m for m in coll.distinct("mecanismo") if m]) # mecanismo
    materials = sorted([m for m in coll.distinct("material_caja") if m]) # material_caja

    return render_template(
        "results.html",
        items=items, total=total, page=page, pages=pages,
        brand=brand, country=country, mechanism=mechanism, material=material,
        min_price=min_price, max_price=max_price,
        brands=brands, countries=countries, mechanisms=mechanisms, materials=materials,
        title="Relojes"
    )

# ----------------- CARRITO (rutas) -----------------
@app.route("/cart", methods=["GET"])
def cart():
    items, subtotal, iva, total = _cart_items_summary()
    return render_template("cart.html",
                           items=items, subtotal=subtotal, iva=iva, total=total,
                           title="Cesta")

@app.route("/add_to_cart/<watch_id>", methods=["GET"])
@app.route("/add-to-cart/<watch_id>", methods=["GET"])
def add_to_cart(watch_id):
    cart = _cart_get()
    cart[watch_id] = cart.get(watch_id, 0) + 1
    _cart_set(cart)
    ref = request.referrer or url_for("cart")
    sep = "&" if ref and "?" in ref else "?"
    return redirect(f"{ref}{sep}added=1")

@app.route("/cart/update", methods=["POST"])
def cart_update():
    cart = {}
    for key, val in request.form.items():
        if key.startswith("qty_"):
            sid = key.replace("qty_", "")
            try:
                qty = max(0, int(val))
            except ValueError:
                qty = 0
            if qty > 0:
                cart[sid] = qty
    _cart_set(cart)
    return redirect(url_for("cart"))

@app.route("/cart/remove/<watch_id>", methods=["GET"])
def cart_remove(watch_id):
    cart = _cart_get()
    if watch_id in cart:
        cart.pop(watch_id)
        _cart_set(cart)
    return redirect(url_for("cart"))

@app.route("/cart/clear", methods=["GET"])
def cart_clear():
    _cart_set({})
    return redirect(url_for("cart"))

# ----------------- Páginas estáticas mínimas -----------------
@app.route("/nosotros", methods=["GET"])
def nosotros():
    return render_template("nosotros.html", title="Nosotros")

@app.route("/contacto", methods=["GET"])
def contacto():
    return render_template("contacto.html", title="Contacto")

@app.route("/coleccion", methods=["GET"])
def coleccion():
    return render_template("coleccion.html", title="Colección")
# ==========================================
#   RUTAS DE ADMINISTRACIÓN DE PRODUCTOS
# ==========================================

@app.route("/admin/productos")
@roles_required("admin", "super")
def admin_products():
    # Buscador simple para el admin
    q_str = request.args.get("q", "")
    query = {}
    if q_str:
        query["name"] = {"$regex": q_str, "$options": "i"}
    
    # Paginación simple
    page = int(request.args.get("page", 1))
    limit = 20
    total = coll.count_documents(query)
    
    products = list(coll.find(query).skip((page-1)*limit).limit(limit))
    
    # Convertimos ObjectId a string
    for p in products:
        p["sid"] = str(p["_id"])
        
    return render_template("admin_products.html", 
                           products=products, 
                           total=total, 
                           page=page, 
                           q=q_str,
                           title="Gestión de Catálogo")

@app.route("/admin/producto/nuevo", methods=["POST"])
@roles_required("admin", "super")
def admin_add_product():
    # Recogemos datos del formulario
    name = request.form.get("name")
    brand = request.form.get("brand")
    price = request.form.get("price")
    image = request.form.get("image")
    
    if name and brand and price:
        try:
            coll.insert_one({
                "name": name,
                "product_name_detail": name, # Por compatibilidad con tu CSV
                "brand": brand,
                "price": float(price),
                "imagen": image or "",
                "created_at": datetime.utcnow()
            })
        except ValueError:
            pass # Error de conversión de precio
            
    return redirect(url_for('admin_products'))

@app.route("/admin/producto/borrar/<pid>", methods=["POST"])
@roles_required("admin", "super")
def admin_delete_product(pid):
    # BORRADO FÍSICO (Cumple requisito de escritura/borrado)
    coll.delete_one({"_id": ObjectId(pid)})
    return redirect(url_for('admin_products'))

@app.route("/admin/producto/editar/<pid>", methods=["POST"])
@roles_required("admin", "super")
def admin_edit_product(pid):
    # ACTUALIZACIÓN (Cumple requisito de escritura)
    name = request.form.get("name")
    brand = request.form.get("brand")
    price = request.form.get("price")
    
    update_data = {}
    if name: 
        update_data["name"] = name
        update_data["product_name_detail"] = name
    if brand: update_data["brand"] = brand
    if price: 
        try:
            update_data["price"] = float(price)
        except:
            pass
            
    if update_data:
        coll.update_one({"_id": ObjectId(pid)}, {"$set": update_data})
        
    return redirect(url_for('admin_products'))
# ==========================================
#   ESTADÍSTICAS (FRAMEWORK DE AGREGACIÓN)
# ==========================================
@app.route("/stats")
def stats():
    # 1. Top Marcas por Precio Medio
    pipeline_marcas = [
        {"$group": {"_id": "$brand", "avg_price": {"$avg": "$price"}, "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 2}}}, 
        {"$sort": {"avg_price": -1}}, 
        {"$limit": 5}
    ]
    top_brands = list(coll.aggregate(pipeline_marcas))

    # 2. Distribución por Mecanismo
    pipeline_mecanismo = [
        {"$group": {"_id": "$mecanismo", "total": {"$sum": 1}}},
        {"$sort": {"total": -1}},
        {"$limit": 5} # Top 5 mecanismos
    ]
    by_mechanism = list(coll.aggregate(pipeline_mecanismo))

    # 3. NUEVO: Top Materiales (Gráfico Polar)
    pipeline_material = [
        {"$match": {"material_caja": {"$nin": [None, ""]}}}, # Que no esté vacío
        {"$group": {"_id": "$material_caja", "total": {"$sum": 1}}},
        {"$sort": {"total": -1}},
        {"$limit": 6} # Los 6 materiales más comunes
    ]
    by_material = list(coll.aggregate(pipeline_material))

    # 4. NUEVO: Rangos de Precio (Uso de $bucket - Nivel Avanzado)
    pipeline_rangos = [
        {
            "$bucket": {
                "groupBy": "$price",
                "boundaries": [0, 5000, 15000, 50000, 10000000],
                "default": "Otros",
                "output": {"count": {"$sum": 1}}
            }
        }
    ]
    price_ranges = list(coll.aggregate(pipeline_rangos))
    
    # Mapeo de nombres feos (0-5000) a etiquetas bonitas para la gráfica
    labels_map = {
        0: "Accesible (menos de 5k)",
        5000: "Lujo (5k-15k)",
        15000: "Alta Gama (15k-50k)",
        50000: "Colección (más de 50k)"
    }
    
    # Preparamos los datos para el gráfico de rangos
    ranges_data = []
    for r in price_ranges:
        label = labels_map.get(r["_id"], "Otros")
        ranges_data.append({"label": label, "count": r["count"]})

    # Datos para la tabla de países (sin cambios)
    pipeline_pais = [
        {"$match": {"pais_marca": {"$ne": None}}},
        {"$group": {"_id": "$pais_marca", "avg_price": {"$avg": "$price"}, "total_relojes": {"$sum": 1}}},
        {"$sort": {"avg_price": -1}}
    ]
    by_country = list(coll.aggregate(pipeline_pais))

    return render_template("stats.html", 
                           top_brands=top_brands, 
                           by_mechanism=by_mechanism,
                           by_material=by_material, # Pasamos los nuevos datos
                           ranges_data=ranges_data, # Pasamos los nuevos datos
                           by_country=by_country,
                           title="Market Intelligence")
# ----------------- Run -----------------
if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")