-- Additional seed data for integration tests
-- This complements the data in docker/postgres/init.sql

-- Insert some sample customers
INSERT INTO ecommerce.customers (email, first_name, last_name, phone) VALUES
    ('john.doe@example.com', 'John', 'Doe', '+1-555-0101'),
    ('jane.smith@example.com', 'Jane', 'Smith', '+1-555-0102'),
    ('bob.johnson@example.com', 'Bob', 'Johnson', '+1-555-0103');

-- Insert some sample orders
INSERT INTO ecommerce.orders (customer_id, order_number, status, total_amount) VALUES
    (1, 'ORD-2024-001', 'delivered', 1349.98),
    (2, 'ORD-2024-002', 'pending', 29.99),
    (1, 'ORD-2024-003', 'shipped', 269.98);

-- Insert some sample users for auth
INSERT INTO auth.users (username, email, password_hash, email_verified) VALUES
    ('admin', 'admin@example.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5NU7TcuNsa58i', true),
    ('testuser', 'test@example.com', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5NU7TcuNsa58i', true);

-- Assign roles
INSERT INTO auth.user_roles (user_id, role_id) VALUES
    (1, 1), -- admin role
    (2, 2); -- user role

-- Insert some analytics events
INSERT INTO analytics.events (event_type, user_id, session_id, page_url) VALUES
    ('page_view', 1, 'sess-001', '/products'),
    ('page_view', 1, 'sess-001', '/products/laptop-pro-15'),
    ('add_to_cart', 1, 'sess-001', '/products/laptop-pro-15'),
    ('page_view', 2, 'sess-002', '/'),
    ('page_view', 2, 'sess-002', '/products');

