# Implementation plan

| Step | Work | State |
|---|---|---|
| 1 | Audit code, data and design | Done |
| 2 | Alembic migrations, rehearsed on a copy of the database | Done |
| 3 | Split the API into routers; add categories, search, addresses, payments | Done |
| 4 | Safe checkout: stored prices, address copy, one order per checkout | Done |
| 5 | A checked photo for every product | Done, see IMAGE_AUDIT.md |
| 6 | New responsive shop | Done |
| 7 | Tests and browser checks | Done, see TEST_REPORT.md |
| 8 | Documentation | Done |

## Decisions

- **Kept FastAPI, PostgreSQL and plain JavaScript.** The shop needs no build step, so a framework would add tools without a benefit at this size.
- **`customers` stays the users table.** Renaming it would break existing queries and gain nothing.
- **Old addresses still work.** `/signup`, `/login`, `/products/search` and `/my-orders` run the same code as the new ones.
- **An order is made from the saved cart.** The old request that sent its own item list is refused with a clear error, so the shop cannot order something the cart does not show.
- **No Redis, RabbitMQ or Docker yet.** SYSTEM_DESIGN.md says when each becomes worth it.

## Not included

- A real payment gateway: it needs a merchant account and keys.
- Real delivery, riders and live tracking.
- An admin screen. Admins use the API at `/docs`.
- Email verification and password reset: they need an email service.
