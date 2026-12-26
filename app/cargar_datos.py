import csv
import os
from pymongo import MongoClient

# --- CONFIGURACIÓN ---
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = "luxury_watches_db"
COLL_NAME = "watches"
CSV_FILE = os.getenv("CSV_FILE", "relojes.csv")

def cargar_base_datos():
    # 1. Conexión
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    collection = db[COLL_NAME]

    # 2. Limpieza: Borramos lo anterior para empezar de cero
    print(f"🧹 Limpiando colección '{COLL_NAME}'...")
    collection.delete_many({})

    # 3. Lectura del CSV
    print(f"📂 Leyendo archivo '{CSV_FILE}'...")
    lista_relojes = []
    
    try:
        with open(CSV_FILE, mode='r', encoding='utf-8') as f:
            
            reader = csv.DictReader(f, delimiter=';')
            
            for row in reader:
                # Convertimos el precio de texto ("4500.0") a número (4500.0)
                # para que funcionen los filtros de "Mayor a menor precio"
                try:
                    if row.get('price'):
                        row['price'] = float(row['price'])
                    else:
                        row['price'] = 0.0
                except ValueError:
                    row['price'] = 0.0

                lista_relojes.append(row)
                
        # 4. Inserción masiva
        if lista_relojes:
            collection.insert_many(lista_relojes)
            print("-" * 40)
            print(f"🚀 ¡ÉXITO! Se han cargado {len(lista_relojes)} relojes en MongoDB.")
            print("-" * 40)
        else:
            print("⚠️ El CSV parece estar vacío.")

    except FileNotFoundError:
        print(f"❌ ERROR: No encuentro el archivo '{CSV_FILE}'.")
        print("Asegúrate de que está en la misma carpeta que este script.")
    except Exception as e:
        print(f"❌ Ocurrió un error inesperado: {e}")

if __name__ == "__main__":
    cargar_base_datos()