-- Safe pattern: nullable column, no default (no table rewrite).
ALTER TABLE orders ADD COLUMN customer_note TEXT;
