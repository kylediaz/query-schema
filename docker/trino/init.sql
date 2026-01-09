-- Sample schemas for Trino memory connector
-- Run with: trino --file /docker/init.sql

-- Create schemas
CREATE SCHEMA IF NOT EXISTS memory.ecommerce;
CREATE SCHEMA IF NOT EXISTS memory.analytics;
CREATE SCHEMA IF NOT EXISTS memory.warehouse;

-- =============================================
-- E-commerce Schema
-- =============================================

CREATE TABLE IF NOT EXISTS memory.ecommerce.products (
    id BIGINT,
    name VARCHAR,
    description VARCHAR,
    price DECIMAL(10, 2),
    stock_quantity INTEGER,
    category VARCHAR,
    sku VARCHAR,
    created_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory.ecommerce.customers (
    id BIGINT,
    email VARCHAR,
    first_name VARCHAR,
    last_name VARCHAR,
    phone VARCHAR,
    country VARCHAR,
    created_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory.ecommerce.orders (
    id BIGINT,
    customer_id BIGINT,
    order_number VARCHAR,
    status VARCHAR,
    total_amount DECIMAL(10, 2),
    shipping_cost DECIMAL(10, 2),
    tax_amount DECIMAL(10, 2),
    created_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory.ecommerce.order_items (
    id BIGINT,
    order_id BIGINT,
    product_id BIGINT,
    quantity INTEGER,
    unit_price DECIMAL(10, 2)
);

-- =============================================
-- Analytics Schema  
-- =============================================

CREATE TABLE IF NOT EXISTS memory.analytics.page_views (
    id BIGINT,
    session_id VARCHAR,
    user_id BIGINT,
    page_url VARCHAR,
    referrer VARCHAR,
    device_type VARCHAR,
    browser VARCHAR,
    country VARCHAR,
    viewed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory.analytics.events (
    id BIGINT,
    event_type VARCHAR,
    user_id BIGINT,
    session_id VARCHAR,
    properties VARCHAR,
    created_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS memory.analytics.daily_metrics (
    metric_date DATE,
    metric_name VARCHAR,
    metric_value DECIMAL(15, 2),
    dimensions VARCHAR
);

-- =============================================
-- Data Warehouse Schema
-- =============================================

CREATE TABLE IF NOT EXISTS memory.warehouse.fact_sales (
    sale_id BIGINT,
    product_id BIGINT,
    customer_id BIGINT,
    quantity INTEGER,
    unit_price DECIMAL(10, 2),
    total_amount DECIMAL(10, 2),
    sale_date DATE
);

CREATE TABLE IF NOT EXISTS memory.warehouse.dim_products (
    product_id BIGINT,
    product_name VARCHAR,
    category VARCHAR,
    subcategory VARCHAR,
    brand VARCHAR
);

CREATE TABLE IF NOT EXISTS memory.warehouse.dim_customers (
    customer_id BIGINT,
    customer_name VARCHAR,
    segment VARCHAR,
    region VARCHAR,
    country VARCHAR
);

CREATE TABLE IF NOT EXISTS memory.warehouse.dim_time (
    date_id DATE,
    year INTEGER,
    quarter INTEGER,
    month INTEGER,
    week INTEGER,
    day_of_week INTEGER
);

-- Insert sample data
INSERT INTO memory.ecommerce.products VALUES
    (1, 'Laptop Pro 15', 'High-performance laptop', 1299.99, 50, 'Electronics', 'LAP-001', TIMESTAMP '2024-01-01 00:00:00'),
    (2, 'Wireless Mouse', 'Ergonomic wireless mouse', 29.99, 200, 'Electronics', 'MOU-001', TIMESTAMP '2024-01-01 00:00:00'),
    (3, 'Standing Desk', 'Adjustable standing desk', 499.99, 25, 'Furniture', 'DSK-001', TIMESTAMP '2024-01-01 00:00:00');

INSERT INTO memory.ecommerce.customers VALUES
    (1, 'alice@example.com', 'Alice', 'Smith', '+1234567890', 'USA', TIMESTAMP '2024-01-15 00:00:00'),
    (2, 'bob@example.com', 'Bob', 'Jones', '+1987654321', 'Canada', TIMESTAMP '2024-02-01 00:00:00');

INSERT INTO memory.warehouse.dim_products VALUES
    (1, 'Laptop Pro 15', 'Electronics', 'Computers', 'TechBrand'),
    (2, 'Wireless Mouse', 'Electronics', 'Accessories', 'TechBrand'),
    (3, 'Standing Desk', 'Furniture', 'Office', 'OfficeCo');
