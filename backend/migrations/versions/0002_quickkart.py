"""QuickKart: categories, addresses, payments, stored order prices, images, safer accounts.

No row is deleted. Old orders keep empty price columns, because the price paid was never stored.
"""
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.execute("""
    -- Categories: products.category (text) becomes a link to its own table
    CREATE TABLE categories (
        category_id SERIAL PRIMARY KEY,
        name VARCHAR(50) NOT NULL UNIQUE,
        slug VARCHAR(60) NOT NULL UNIQUE,
        sort_order INTEGER NOT NULL DEFAULT 100
    );
    INSERT INTO categories (name, slug, sort_order)
    SELECT c, trim(both '-' from regexp_replace(lower(c), '[^a-z0-9]+', '-', 'g')),
           coalesce(array_position(ARRAY['Fruits','Vegetables','Dairy','Bakery','Snacks','Beverages',
                                         'Grocery','Personal Care','Household'], c) * 10, 100)
    FROM (SELECT DISTINCT category::text AS c FROM products WHERE trim(category) <> '') t;

    ALTER TABLE products
        ADD COLUMN category_id INTEGER REFERENCES categories (category_id),
        ADD COLUMN mrp NUMERIC(10,2),
        ADD COLUMN unit VARCHAR(30),
        ADD COLUMN description TEXT,
        ADD COLUMN image_path VARCHAR(200),
        ADD COLUMN image_status VARCHAR(20) NOT NULL DEFAULT 'missing',
        ADD COLUMN is_essential BOOLEAN NOT NULL DEFAULT false,
        ADD COLUMN created_at TIMESTAMPTZ,
        ADD COLUMN updated_at TIMESTAMPTZ;
    -- Set after adding, so old rows stay empty instead of getting a made-up date
    ALTER TABLE products ALTER created_at SET DEFAULT now(), ALTER updated_at SET DEFAULT now();
    UPDATE products p SET category_id = c.category_id FROM categories c WHERE c.name = p.category;
    UPDATE products SET stock = 0 WHERE stock IS NULL;
    ALTER TABLE products
        DROP COLUMN category,
        ALTER price TYPE NUMERIC(10,2) USING round(price::numeric, 2),
        ALTER stock SET NOT NULL,
        ALTER stock SET DEFAULT 0,
        ADD CONSTRAINT ck_products_price CHECK (price >= 0),
        ADD CONSTRAINT ck_products_stock CHECK (stock >= 0),
        ADD CONSTRAINT ck_products_mrp CHECK (mrp IS NULL OR mrp >= price),
        ADD CONSTRAINT ck_products_image_status CHECK (image_status IN ('verified', 'representative', 'missing'));
    CREATE INDEX ix_products_category_id ON products (category_id);

    -- Accounts
    ALTER TABLE customers
        ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0,
        ADD COLUMN created_at TIMESTAMPTZ;
    ALTER TABLE customers ALTER created_at SET DEFAULT now();
    CREATE UNIQUE INDEX uq_customers_login_email ON customers (lower(email)) WHERE password_hash IS NOT NULL;

    CREATE TABLE addresses (
        address_id SERIAL PRIMARY KEY,
        customer_id INTEGER NOT NULL REFERENCES customers (customer_id),
        full_name VARCHAR(100) NOT NULL,
        phone VARCHAR(10) NOT NULL,
        line1 VARCHAR(150) NOT NULL,
        line2 VARCHAR(150),
        city VARCHAR(50) NOT NULL,
        pincode VARCHAR(6) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    );
    CREATE INDEX ix_addresses_customer_id ON addresses (customer_id);

    -- Orders
    UPDATE orders SET status = 'placed' WHERE status IS NULL;
    ALTER TABLE orders
        ALTER status SET NOT NULL,
        ALTER status SET DEFAULT 'placed',
        ALTER created_at TYPE TIMESTAMPTZ,
        ADD COLUMN updated_at TIMESTAMPTZ,
        ADD COLUMN subtotal NUMERIC(12,2),
        ADD COLUMN delivery_fee NUMERIC(10,2),
        ADD COLUMN total NUMERIC(12,2),
        ADD COLUMN delivery_address JSONB,
        ADD COLUMN idempotency_key VARCHAR(64),
        ADD CONSTRAINT uq_orders_idempotency UNIQUE (customer_id, idempotency_key),
        ADD CONSTRAINT ck_orders_status
            CHECK (status IN ('placed', 'packed', 'out_for_delivery', 'delivered', 'cancelled'));
    CREATE INDEX ix_orders_customer_id ON orders (customer_id);

    ALTER TABLE order_items
        ADD COLUMN product_name VARCHAR(100),
        ADD COLUMN unit_price NUMERIC(10,2),
        ADD CONSTRAINT ck_order_items_quantity CHECK (quantity > 0);
    CREATE INDEX ix_order_items_order_id ON order_items (order_id);
    CREATE INDEX ix_order_items_product_id ON order_items (product_id);

    CREATE TABLE payments (
        payment_id SERIAL PRIMARY KEY,
        order_id INTEGER NOT NULL UNIQUE REFERENCES orders (order_id),
        method VARCHAR(20) NOT NULL,
        status VARCHAR(20) NOT NULL,
        amount NUMERIC(12,2) NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
        updated_at TIMESTAMPTZ,
        CONSTRAINT ck_payments_method CHECK (method IN ('cod', 'test_online')),
        CONSTRAINT ck_payments_status
            CHECK (status IN ('pending', 'collected', 'test_paid', 'test_refunded', 'cancelled'))
    );
    """)


def downgrade():
    raise RuntimeError("Refusing: this would delete addresses, payments and order prices. Restore a backup instead.")
