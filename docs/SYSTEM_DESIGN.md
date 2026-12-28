# System design

QuickKart is one FastAPI service, one PostgreSQL database and a static web shop. This page explains how the parts work,
which rules keep orders correct, and what would change with more traffic.

## 1. High-level design

```mermaid
flowchart LR
  B[Browser: HTML, CSS, JS modules] -->|HTTPS, JSON| A[FastAPI service]
  B -->|photos, fonts, scripts| S[Static files, served by FastAPI]
  A -->|SQLAlchemy pool| P[(PostgreSQL)]
  A --- M[In-memory cache and rate limits]
```

| Choice | Reason |
|---|---|
| One service | Cart, stock and orders change together in one transaction. Splitting them would need distributed transactions. |
| PostgreSQL | Row locks and constraints protect stock and money. |
| Shop served by the API | Same origin, so no CORS and one thing to deploy. |
| Plain JavaScript modules | No build step, about 48 KB of source. |

## 2. Low-level design

```mermaid
flowchart TB
  main[main.py: headers, logging, errors] --> catalog[routers/catalog.py]
  main --> accounts[routers/accounts.py]
  main --> cart[routers/cart.py]
  main --> orders[routers/orders.py]
  accounts & cart & orders --> auth[auth.py]
  orders --> cart
  catalog --> cache[cache.py]
  accounts & orders --> limit[ratelimit.py]
  catalog & accounts & cart & orders --> models[models.py] --> db[(database.py)]
```

`schemas.py` checks every request and shapes every answer. `config.py` holds the shop rules: delivery fee ₹25, free from ₹199.

Frontend: `api.js` (requests), `cart.js` (cart state), `ui.js` (cards, forms, safe HTML), `shop.js`, `orders.js` and
`account.js` (pages), `search.js` (suggestions), `app.js` (page address to page).

## 3. Database

See [DATABASE_DESIGN.md](DATABASE_DESIGN.md) for the ER diagram.

## 4. Login

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant D as PostgreSQL
  B->>A: POST /auth/login
  A->>A: Rate limit: 5 per minute per address and email
  A->>D: Find the account
  A->>A: Compare the bcrypt hash
  A-->>B: JWT, 60 minutes, with the token version
  B->>A: Request with Bearer token
  A->>D: Load the customer, compare the version
  B->>A: POST /auth/logout
  A->>D: token_version + 1, so every older token stops working
```

The role is read from the database on every request, never trusted from the token. The token is kept in `localStorage`,
so a script injected into the page could read it. Two things reduce that risk: all text is escaped, and the
Content-Security-Policy only allows the shop's own scripts. An HttpOnly cookie with CSRF protection would be stronger.

## 5. Cart

The cart is stored in the database, so it follows the customer to other devices. Each change locks that customer's cart
row, checks stock and returns the whole cart with its amounts. The server calculates every amount.

## 6. Placing an order

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant D as PostgreSQL
  B->>A: POST /orders with Idempotency-Key and expected_total
  A->>D: BEGIN, lock the cart
  A->>D: Order with this key already there?
  alt yes
    A-->>B: 200, the first order
  else no
    A->>D: Lock products in id order
    A->>A: Check stock and total
    A->>D: Reduce stock, save order, items, payment, empty the cart
    A->>D: COMMIT
    A-->>B: 201, the new order
  end
```

| Problem | Protection |
|---|---|
| Double click, or a retry after a lost answer | Cart lock, and a unique key per customer |
| Two buyers, one last item | `SELECT … FOR UPDATE` on products, and `CHECK (stock >= 0)` |
| Two orders blocking each other | Products are always locked in id order, also when cancelling |
| Price changed while the shopper was reading | `expected_total` does not match: 409, nothing saved |
| Something fails halfway | One transaction: nothing is saved |

### Order life

```mermaid
stateDiagram-v2
  [*] --> placed
  placed --> packed: admin
  placed --> cancelled: customer or admin
  packed --> out_for_delivery: admin
  packed --> cancelled: admin
  out_for_delivery --> delivered: admin
  delivered --> [*]
  cancelled --> [*]
```

Cancelling returns the stock. Cash payments go from `pending` to `collected` on delivery. The online method is a test:
it is saved as `test_paid`, and no gateway is contacted.

## 7. Product photos

Photos are 600 × 600 WebP files in `frontend/static/images/products`. The database stores only the path, so moving them to
object storage behind a CDN means changing the path. `backend/data/catalog.json` keeps each photo's source and licence.

## 8. Deployment

```mermaid
flowchart LR
  U[Users] --> H[Host with HTTPS] --> W[uvicorn, one process] --> D[(Managed PostgreSQL)]
```

1. Set `DATABASE_URL` and a long random `SECRET_KEY`.
2. Run `alembic upgrade head`, then `python -m backend.seed_catalog` for an empty shop.
3. Start `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --proxy-headers`.
4. Point the health check at `/health`.

Behind a proxy, set uvicorn's `--forwarded-allow-ips` to the proxy, or all visitors share one rate limit.

## 9. Growing

| Technology | Needed when | Now |
|---|---|---|
| Connection pool | Always | In use: 5 connections, 10 extra, set with `DB_POOL_SIZE` and `DB_MAX_OVERFLOW` |
| Rate limits | Always | In use, in memory |
| Cache | Many readers | In use: 30 seconds, in memory, cleared when stock changes |
| Redis | A second server process starts | Not used. Cache and rate limits would move there, because each process has its own memory |
| CDN | Visitors are far away or photos use much bandwidth | Not used. Photos can be cached for a day |
| Background jobs | Emails, invoices or stock reports exist | Not used: nothing runs after an order |
| RabbitMQ | Several services must react to an order | Not used |
| Docker | The host needs it, or several people develop | Not used: one command starts the project |
| Read replica, trigram index | Search over tens of thousands of products gets slow | Not used: 59 products |

## Known limits

- One server process only, because of the in-memory cache and rate limits.
- No payment gateway, email or delivery tracking.
- The delivery time is a fixed estimate from the settings.
