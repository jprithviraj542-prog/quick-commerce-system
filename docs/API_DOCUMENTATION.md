# API documentation

Try every endpoint at `http://127.0.0.1:8000/docs`. Protected endpoints need `Authorization: Bearer <token>`.

| Endpoint | Who | What it does |
|---|---|---|
| `GET /health` | Everyone | 200, or 503 if the database is not reachable |
| `GET /config` | Everyone | Delivery fee, free delivery limit, payment methods |
| `GET /products` | Everyone | `page`, `limit` (1 to 100), `category` (slug, repeatable), `essential`, `in_stock`, `sort` (`default`, `price_asc`, `price_desc`, `name`, `popular`) |
| `GET /products/{id}` | Everyone | One product with description and related products |
| `GET /products/recommended` | Logged in | Products from the categories this customer buys most |
| `GET /categories` | Everyone | Categories with product counts |
| `GET /search?q=` | Everyone | Every word must be in the name or category |
| `POST /auth/register`, `POST /auth/login` | Everyone | Create an account, get a token |
| `POST /auth/logout` | Logged in | Ends all sessions of this customer |
| `GET /me` | Logged in | Own account |
| `GET`, `POST /addresses`, `DELETE /addresses/{id}` | Logged in | Own addresses |
| `GET /cart`, `DELETE /cart` | Logged in | Read or empty the cart |
| `POST /cart/items`, `PATCH`, `DELETE /cart/items/{id}` | Logged in | Change the cart. Each answer is the whole cart. |
| `POST /orders` | Logged in | Order the cart |
| `GET /orders`, `GET /orders/{id}` | Logged in | Own orders. Admins can open any order. |
| `POST /orders/{id}/cancel` | Logged in | Cancel until the order is packed |
| `POST /products` | Admin | Add a product |
| `PATCH /orders/{id}/status` | Admin | Move an order to its next status |
| `GET /customers` | Admin | All customers |

Lists return one page. The header `X-Total-Count` has the number of all matches.

The first version's `/signup`, `/login`, `/products/search` and `/my-orders` still work and run the same code.

## Example

```powershell
$api = "http://127.0.0.1:8000"
$login = @{ email = "you@example.com"; password = "<your password>" } | ConvertTo-Json
$token = (Invoke-RestMethod "$api/auth/login" -Method Post -Body $login -ContentType application/json).access_token
$me = @{ Authorization = "Bearer $token" }

Invoke-RestMethod "$api/cart/items" -Method Post -Headers $me -ContentType application/json -Body '{"product_id": 1, "quantity": 2}'

$address = '{"full_name": "Asha", "phone": "9876543210", "line1": "12 Main Road", "city": "Satara", "pincode": "415001"}'
$saved = Invoke-RestMethod "$api/addresses" -Method Post -Headers $me -ContentType application/json -Body $address

$order = @{ address_id = $saved.address_id; payment_method = "cod" } | ConvertTo-Json
$key = @{ "Idempotency-Key" = [guid]::NewGuid().ToString() }
Invoke-RestMethod "$api/orders" -Method Post -Headers ($me + $key) -ContentType application/json -Body $order
```

## Errors

Errors look like `{"detail": "Only 3 units available"}`. For 422, `detail` is a list with one entry per wrong field.

| Code | Meaning |
|---|---|
| 400 | Not possible now: empty cart, too many units, wrong next status |
| 401 | Not logged in, or the session ended |
| 403 | Not allowed: another customer's order, or admin only |
| 404 | Does not exist |
| 409 | Stock or prices changed. Reload the cart. |
| 422 | A field is missing or wrong |
| 429 | Too many tries. Wait for `Retry-After` seconds. |
| 500 | A fault on the server, with a reference number that is also in the log |
