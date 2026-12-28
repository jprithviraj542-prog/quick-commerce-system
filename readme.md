# Quick Commerce System

A grocery ordering app: a FastAPI and PostgreSQL backend with a simple web shop.

## Features
- **Accounts:** sign-up and login with bcrypt passwords and JWT tokens (60 minutes), with customer and admin roles
- **Products:** pages, name search and a 30-second cache
- **Cart:** saved in the database, with stock checks
- **Orders:** stock is locked while ordering, so two buyers cannot buy the last item. If one item fails, nothing is saved.
- **Order status:** placed, packed, out for delivery, delivered. Cancelling returns the stock.
- **Rate limits:** 5 login tries and 10 orders per minute

## Setup (Windows)
1. `python -m venv venv`, then `.\venv\Scripts\Activate.ps1`
2. `python -m pip install -r requirements.txt`
3. Create a PostgreSQL database named `quick_commerce`.
4. Copy `.env.example` to `.env` and fill it in. `SECRET_KEY` must be a long random text.
5. `uvicorn backend.app.main:app --reload`
6. Open http://127.0.0.1:8000/app for the shop, or http://127.0.0.1:8000/docs for the API.

New accounts are customers. To make an admin, run this in the database:
```sql
UPDATE customers SET role = 'admin' WHERE email = 'you@example.com';
```

## API
| Endpoint | Who |
|---|---|
| `POST /signup`, `POST /login` | Everyone |
| `GET /products`, `GET /products/search?q=` | Everyone |
| `GET /me`, `GET /my-orders`, `GET /orders/{id}` | Logged in (own orders only) |
| `GET /cart`, `POST /cart/items`, `PATCH` or `DELETE /cart/items/{id}`, `DELETE /cart` | Logged in |
| `POST /orders` | Logged in |
| `POST /products`, `GET /customers`, `PATCH /orders/{id}/status` | Admin |

## Tests
The tests **delete everything** in their database, so they only accept a local one with `test` in its name.
```powershell
python -m pip install -r requirements-dev.txt
$env:TEST_DATABASE_URL="postgresql://postgres:<password>@localhost:5432/quick_commerce_test"
python -m pytest tests
```

## Limitations
- No online payment or delivery tracking.
- An order does not store the price paid, so its total uses the current product price.
- The cache and rate limits live in memory, so they work for one server process only.
- Product photos come from Open Food Facts, which receives the product names.

## Tech stack
Python 3.12, FastAPI, SQLAlchemy, PostgreSQL, Pydantic, HTML and JavaScript

## Author
Prithviraj Vikas Jadhav
