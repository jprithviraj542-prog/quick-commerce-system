# Database design

PostgreSQL. The tables are created and changed only by the Alembic migrations in `backend/migrations`.

```mermaid
erDiagram
  customers ||--o{ addresses : saves
  customers ||--o| carts : has
  customers ||--o{ orders : places
  carts ||--o{ cart_items : contains
  products ||--o{ cart_items : "is in"
  categories ||--o{ products : groups
  orders ||--|{ order_items : contains
  products ||--o{ order_items : "was sold as"
  orders ||--o| payments : "is paid by"
  customers { int customer_id PK
    string email "unique for accounts with a password"
    string password_hash
    string role
    int token_version }
  categories { int category_id PK
    string name UK
    string slug UK
    int sort_order }
  products { int product_id PK
    int category_id FK
    string product_name
    numeric price
    numeric mrp "only when higher than price"
    int stock
    string image_path
    string image_status }
  addresses { int address_id PK
    int customer_id FK
    string phone
    string pincode }
  carts { int cart_id PK
    int customer_id FK "unique" }
  cart_items { int cart_item_id PK
    int cart_id FK
    int product_id FK
    int quantity }
  orders { int order_id PK
    int customer_id FK
    string status
    numeric subtotal
    numeric delivery_fee
    numeric total
    jsonb delivery_address "copy"
    string idempotency_key "unique per customer" }
  order_items { int item_id PK
    int order_id FK
    int product_id FK
    int quantity
    string product_name "copy"
    numeric unit_price "copy" }
  payments { int payment_id PK
    int order_id FK "unique"
    string method
    string status
    numeric amount }
```

`customers` is the users table. It kept its name so existing data and queries stay valid.

## Rules the database enforces

- Prices and stock are never negative. `mrp` is empty or at least the price.
- Order and payment statuses come from fixed lists.
- A product appears once per cart. An order has at most one payment.
- One `idempotency_key` per customer makes at most one order.
- Every reference points to a real row.

## Indexes

Foreign keys used in lookups are indexed: products by category, orders and addresses by customer, order items by order and product.
`idx_products_name_lower` comes from the first version. Search now matches words anywhere in the name, which reads the whole
table: fine for 59 products. For a large catalogue, use a `pg_trgm` index.

## Migrations

| Revision | Content |
|---|---|
| `0001` | The first version's tables. Skips tables that already exist, so an old database can start using migrations. |
| `0002` | Categories, addresses, payments, stored prices, photos, checks and indexes. Deletes no row. |

`products.category` (text) became a link to `categories`. Old orders keep empty price columns, because the price paid was
never recorded. The API shows them with today's prices and `amounts_are_estimated: true`.

Take a backup first (`pg_dump -Fc`), then run `alembic upgrade head`. Everything runs in one transaction, so a failed upgrade
changes nothing. There is no automatic downgrade: it would delete orders' prices and payments. Restore the backup instead.
