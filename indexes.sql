CREATE INDEX IF NOT EXISTS orders_by_customer_date
    ON orders(customer_id, created_at);
