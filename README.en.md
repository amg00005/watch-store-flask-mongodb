**English** · [Español](README.md)

<p align="center"><img src="assets/header.svg" alt="A running watch dial" width="100%"></p>

# Lunaria: a watch shop with Flask and MongoDB

A web app with catalogue, filters, basket, users, admin panel and statistics. University final project (UAX). The shop, brands and prices are fictional.

**Author:** Amaia Martín Grande

**[Open the live demo](https://amg00005.github.io/watch-store-flask-mongodb/)**

[![Demo preview](assets/demo.png)](https://amg00005.github.io/watch-store-flask-mongodb/)

The demo is a static copy in Spanish. The catalogue and filters work, but it does not save the basket or send forms.

## What it includes

- **Catalogue:** combined filters by brand, movement, material and price, using dynamic MongoDB queries.
- **Statistics:** average price by brand, materials and price ranges, computed with the Aggregation Framework (`$group`, `$match`, `$bucket`).
- **Users and roles:** sign-up, login and permissions. The first registered user becomes the administrator.
- **Admin panel:** create, edit and delete watches.

## How to run it

You need MongoDB on `localhost:27017`.

```bash
pip install -r app/requirements.txt
cp .env.example .env   # fill in SECRET_KEY
python app/demo_data.py
python app/app.py
```

Open `http://localhost:5000`. To use your own catalogue, load a CSV with `CSV_FILE=relojes.csv python app/cargar_datos.py`.

`python tools/exportar_demo.py` rebuilds the demo.
