# Bug report

Bugs found in this audit. Each fix has a test unless noted.

| # | Bug | Effect | Fix |
|---|---|---|---|
| 1 | The email rule existed in the code but not in the real database | Two sign-ups at the same moment could create two accounts with one email | Unique index on login emails, ignoring capitals |
| 2 | Orders did not store prices | Changing a price changed the total of old orders | Name, price and totals are saved with the order |
| 3 | A double click could submit a checkout twice | Two orders, stock taken twice | The cart is locked, and an `Idempotency-Key` returns the first order |
| 4 | Cancelling locked products in a different order than ordering | A cancel and an order at the same moment could block each other and fail | Both lock by product id |
| 5 | Two fast "add" clicks on a new item could collide | Server error (500) | The cart is locked while it changes |
| 6 | `User@x.com` and `user@x.com` were different accounts | Login failed after typing a capital letter | Emails compare without capitals |
| 7 | Very large ids and NUL characters reached the database | Server error (500) | Clean 422 answers |
| 8 | Logout only forgot the token in the browser | A copied token kept working for up to an hour | Logout ends all sessions on the server |
| 9 | Login answered faster for unknown emails | Someone could find out which emails have accounts | Both cases do the same password check (no test: it depends on timing) |
| 10 | Rate limit memory was never cleaned | Memory grew with every new address (no test) | Old entries are removed |
| 11 | Prices used floating point numbers | Sums such as 0.1 × 3 could be wrong | Exact decimal numbers |
| 12 | `/health` never checked the database | It said "healthy" while the shop was down (no test for the failure) | It runs a query and answers 503 on failure |
| 13 | Photos were guessed by name from another website | Wrong or missing pictures, and names sent to a third party | Checked local photos |

Found while testing the new shop in a browser, then fixed and checked again there:

| # | Bug | Fix |
|---|---|---|
| 14 | Typing in the search box while a page was loading lost the focus | A loading page no longer takes focus from the search box |
| 15 | Photos covered the text of the first banner on phones, small laptops and desktops | The text keeps its space, and the number of photos fits the width |
| 16 | The "View cart" bar also showed on the cart and checkout pages | Hidden there |
| 17 | A short password showed "String should have at least 8 characters" | "Use at least 8 characters" |
