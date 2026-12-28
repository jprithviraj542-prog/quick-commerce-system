# QuickKart

A grocery shop with quick-delivery style shopping: FastAPI and PostgreSQL behind a responsive web shop.
It is a portfolio project (first called Quick Commerce System). Nothing is really delivered and no money is taken.

![Home page](docs/screenshots/home.jpg)

| Phone: home | Phone: search | Phone: orders |
|---|---|---|
| ![](docs/screenshots/mobile-home.jpg) | ![](docs/screenshots/mobile-search.jpg) | ![](docs/screenshots/mobile-orders.jpg) |

More: [category page](docs/screenshots/category.jpg), [checkout](docs/screenshots/checkout.jpg)

## Features

- **Shop:** 59 products in 9 categories, each with its own checked photo. Sorting, stock filter and related products.
- **Search:** suggestions while typing, keyboard control, a clear button and a no-results page.
- **Accounts:** bcrypt passwords and JWT login. Logging out ends the session on the server. Customer and admin roles.
- **Cart:** saved in the database, checked against stock, free delivery over ₹199 (otherwise ₹25).
- **Checkout:** saved addresses, cash on delivery, or a clearly labelled online test mode.
- **Safe orders:** stock is locked while ordering. Pressing the button twice makes one order. Old orders keep the prices that were paid.
- **Order history:** placed, packed, out for delivery, delivered. Cancelling returns the stock.

## Technology

Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 17, plain JavaScript modules and CSS (no build step), pytest.

```
Browser (frontend/)  ->  FastAPI (backend/app/routers/)  ->  PostgreSQL
                              accounts, catalog, cart, orders
```

[SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) explains the design and how it would grow.

## Setup (Windows)

1. `python -m venv venv`, then `.\venv\Scripts\Activate.ps1`
2. `python -m pip install -r requirements.txt`
3. Create a PostgreSQL database named `quick_commerce`.
4. Copy `.env.example` to `.env` and fill it in. `SECRET_KEY` must be a long random text.
5. Create or upgrade the tables: `alembic upgrade head`
6. Add the products and photos: `python -m backend.seed_catalog` (safe to repeat; it never changes an existing price or stock)
7. Start it: `uvicorn backend.app.main:app --reload`
8. Open http://127.0.0.1:8000 for the shop, or http://127.0.0.1:8000/docs for the API.

Upgrading a database that already has data? Take a backup first: `pg_dump -Fc -f backup.dump quick_commerce`.

### Settings (`.env`)

| Name | Meaning |
|---|---|
| `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME` | Local database |
| `DATABASE_URL` | Used instead of the five above when the project is online |
| `SECRET_KEY` | Signs the login tokens |
| `DELIVERY_FEE`, `FREE_DELIVERY_OVER`, `DELIVERY_MINUTES` | Optional shop rules: 25, 199, 20 |

New accounts are customers. To make an admin, run this in the database:

```sql
UPDATE customers SET role = 'admin' WHERE email = 'you@example.com';
```

## API example

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/search?q=milk%201l"
```

```json
[
  {
    "product_id": 1, "product_name": "Milk 1L", "category": "Dairy", "price": 60.0, "mrp": null, "stock": 67,
    "unit": "1 L", "image_path": "/static/images/products/1-milk-1l.webp", "image_status": "representative"
  }
]
```

All routes are in [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md).

## Tests

The tests **delete everything** in their database, so they only accept a local one with `test` in its name.

```powershell
python -m pip install -r requirements-dev.txt
$env:TEST_DATABASE_URL="postgresql://postgres:<password>@localhost:5432/quick_commerce_test"
python -m pytest tests
```

Results: [TEST_REPORT.md](docs/TEST_REPORT.md)

## Limitations

- No real payment, delivery, riders or live tracking. The delivery time is a fixed estimate.
- No admin screen: admins use `/docs`. No email verification or password reset.
- 29 photos show one brand or pack size for a product whose name gives none. The product page says so. See [IMAGE_AUDIT.md](docs/IMAGE_AUDIT.md).
- The cache and rate limits live in memory, so they work for one server process only.

## Documents

[Audit](docs/PROJECT_AUDIT.md) · [Plan](docs/IMPLEMENTATION_PLAN.md) · [Bugs](docs/BUG_REPORT.md) · [API](docs/API_DOCUMENTATION.md) · [System design](docs/SYSTEM_DESIGN.md) · [Database](docs/DATABASE_DESIGN.md) · [Tests](docs/TEST_REPORT.md) · [Photos](docs/IMAGE_AUDIT.md)

## Credits

Photos: Wikimedia Commons, Open Food Facts and its sister sites, and rawpixel. Each photographer and licence is on the shop's Photo credits page. Brand names belong to their owners, who are not connected with this project. Icons: Lucide. Fonts: Rubik and Nunito Sans.

## Author

Prithviraj Vikas Jadhav
