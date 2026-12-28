# Project audit

State of the project before the QuickKart rebuild (branch `quickkart`, December 2026).

## What was there

| Part | Finding |
|---|---|
| Backend | FastAPI, one 792-line `main.py`, SQLAlchemy models, bcrypt and JWT login |
| Frontend | One `index.html` with inline CSS and JavaScript, served by FastAPI at `/app` |
| Database | PostgreSQL 17: `products` 59, `customers` 23, `orders` 19, `order_items` 53, `carts` 2, `cart_items` 1 rows |
| Schema changes | `create_all()` at start-up, which never changes an existing table |
| Tests | 28 passing |
| Secrets | `.env` is ignored by Git and was never committed |

## What worked and was kept

- Stock is locked while ordering, so two buyers cannot get the last item.
- Orders follow fixed status steps. Cancelling returns the stock.
- Admin-only routes, own-orders-only access, login and order rate limits.
- All product ids, names, prices and stock.

## Main gaps

- Orders did not store the price paid, an address or a payment.
- Nothing stopped one checkout from being submitted twice.
- Search matched only the start of a name. There were no categories, filters or product pages in the API.
- Product photos were guessed in the browser by searching Open Food Facts by name. The rest showed an emoji.
- Logging out did not end the session on the server.
- Models and the real database had drifted apart (see BUG_REPORT.md).

## Data notes for the owner

Nothing here was changed. Each is a decision for the shop:

- Similar products exist twice: `Milk 1L` and `Milk`, `Apples 1kg` and `Apple`, `Banana` and `Banana 1 dozen`,
  `Tea 250g` and `Tea Powder 250g`.
- 21 of 23 customer rows have no password, so nobody can log in to them. 16 of those rows share two email addresses.
- The 19 old orders have no stored price. They show today's prices, marked as an estimate.
