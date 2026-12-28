"""Tables of the first version. Skips tables that already exist, so old databases can join."""
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    op.execute("""
    CREATE TABLE IF NOT EXISTS products (
        product_id SERIAL PRIMARY KEY,
        product_name VARCHAR(100) NOT NULL,
        category VARCHAR(50),
        price DOUBLE PRECISION NOT NULL,
        stock INTEGER
    );
    CREATE INDEX IF NOT EXISTS ix_products_product_id ON products (product_id);
    CREATE INDEX IF NOT EXISTS idx_products_name_lower ON products (lower(product_name) text_pattern_ops);

    CREATE TABLE IF NOT EXISTS customers (
        customer_id SERIAL PRIMARY KEY,
        customer_name VARCHAR(100) NOT NULL,
        city VARCHAR(50),
        age INTEGER,
        email VARCHAR(100),
        password_hash VARCHAR(255),
        role VARCHAR(30) NOT NULL DEFAULT 'customer'
    );
    CREATE INDEX IF NOT EXISTS ix_customers_customer_id ON customers (customer_id);

    CREATE TABLE IF NOT EXISTS orders (
        order_id SERIAL PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers (customer_id),
        status VARCHAR(30),
        created_at TIMESTAMP DEFAULT now()
    );
    CREATE INDEX IF NOT EXISTS ix_orders_order_id ON orders (order_id);

    CREATE TABLE IF NOT EXISTS order_items (
        item_id SERIAL PRIMARY KEY,
        order_id INTEGER NOT NULL REFERENCES orders (order_id),
        product_id INTEGER NOT NULL REFERENCES products (product_id),
        quantity INTEGER NOT NULL
    );
    CREATE INDEX IF NOT EXISTS ix_order_items_item_id ON order_items (item_id);

    CREATE TABLE IF NOT EXISTS carts (
        cart_id SERIAL PRIMARY KEY,
        customer_id INTEGER NOT NULL UNIQUE REFERENCES customers (customer_id)
    );
    CREATE INDEX IF NOT EXISTS ix_carts_cart_id ON carts (cart_id);

    CREATE TABLE IF NOT EXISTS cart_items (
        cart_item_id SERIAL PRIMARY KEY,
        cart_id INTEGER NOT NULL REFERENCES carts (cart_id),
        product_id INTEGER NOT NULL REFERENCES products (product_id),
        quantity INTEGER NOT NULL,
        CONSTRAINT uq_cart_product UNIQUE (cart_id, product_id),
        CONSTRAINT ck_cart_quantity_positive CHECK (quantity > 0)
    );
    CREATE INDEX IF NOT EXISTS ix_cart_items_cart_item_id ON cart_items (cart_item_id);
    """)


def downgrade():
    raise RuntimeError("Refusing: undoing the first migration would delete every table.")
