# Test report

28 December 2026, Windows 11, Python 3.12, PostgreSQL 17.

## Automated tests: 81 passed, 0 failed

| File | Tests | Covers |
|---|---|---|
| `tests/test_api.py` | 69 | Accounts, login limits, products, search, cart, addresses, checkout, payments, cancelling, admin rules, two buyers at the same moment |
| `tests/test_app.py` | 12 | Shop files, security headers, hidden error details, migrations on an old database, catalogue, one photo per product |

They ran on a separate test database. One warning remains: Starlette suggests a newer test client package. It does not affect the shop.

## Browser test: every step passed on the last run

An automated Chrome session used the shop like a customer, on a copy of the database. It is a one-off check and is not part of `tests/`.

- **Search:** suggestions, arrow keys, Enter, clear button, no results, results page
- **Browsing:** category, sort by price, stock filter, product page, wrong addresses
- **Location:** short PIN refused, saved place fills the checkout address
- **Account:** short password refused, register, delete an address, log out, orders ask for login afterwards
- **Cart:** add as a guest and continue after registering, plus, minus, remove
- **Checkout:** refused without an address, cash order, cart emptied, order cancelled
- **Order history:** an old order without stored prices is marked "About"

Checked separately: a double click on the online test payment made one order, and HTML typed as a name is shown as plain text.

## Screen sizes

| Size | Pages | Sideways scrolling | Broken photos |
|---|---|---|---|
| 375 x 812 phone | 12 | None | 0 |
| 768 x 1024 tablet | 8 | None | 0 |
| 1024 x 768 small laptop | 8 | None | 0 |
| 1440 x 900 desktop | 8 | None | 0 |

Looking at the screenshots found bugs 15 to 17 in BUG_REPORT.md. They were fixed and checked again.

## Real database upgrade

Rehearsed on a copy, then run on the shop's own database after a backup. All 59 products, 23 customers, 19 orders, 53 order items, 2 carts and 1 cart item were compared before and after: identical. All 59 products now have a photo.

## Not tested

- Real phones, Safari and Firefox
- A screen reader (labels, keyboard use and focus were built in, but no one has listened to it)
- Many users at once
- A real payment gateway or an online server: neither exists yet
