[English](README.en.md) · **Español**

<p align="center"><img src="assets/cabecera.svg" alt="Reloj en marcha" width="100%"></p>

# Lunaria: tienda de relojes con Flask y MongoDB

Aplicación web con catálogo, filtros, cesta, usuarios, panel de administración y estadísticas. Proyecto final universitario (UAX). La tienda, las marcas y los precios son ficticios.

**Autora:** Amaia Martín Grande

**[Abrir la demo en el navegador](https://amg00005.github.io/watch-store-flask-mongodb/)**

[![Vista previa de la demo](assets/demo.png)](https://amg00005.github.io/watch-store-flask-mongodb/)

La demo es una copia estática. El catálogo y los filtros funcionan, pero no guarda la cesta ni envía formularios.

## Qué incluye

- **Catálogo:** filtros combinados por marca, mecanismo, material y precio, con consultas dinámicas a MongoDB.
- **Estadísticas:** precio medio por marca, materiales y tramos de precio, calculados con el Aggregation Framework (`$group`, `$match`, `$bucket`).
- **Usuarios y roles:** registro, inicio de sesión y permisos. El primer usuario registrado es el administrador.
- **Panel de administración:** crear, editar y borrar relojes.

## Cómo ejecutarla

Necesitas MongoDB en `localhost:27017`.

```bash
pip install -r app/requirements.txt
cp .env.example .env   # rellena SECRET_KEY
python app/demo_data.py
python app/app.py
```

Abre `http://localhost:5000`. Para usar tu propio catálogo, carga un CSV con `CSV_FILE=relojes.csv python app/cargar_datos.py`.

La demo se regenera con `python tools/exportar_demo.py` y su versión en inglés con `python tools/traducir_demo.py`.
