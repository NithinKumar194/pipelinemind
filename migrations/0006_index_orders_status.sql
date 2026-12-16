-- Safe pattern for large tables: build the index without blocking writes.
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_orders_status ON orders (status);
