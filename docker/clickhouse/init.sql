-- Sample analytics schemas for ClickHouse

-- =============================================
-- Events table - high-volume event tracking
-- =============================================

CREATE TABLE IF NOT EXISTS events (
    event_id UUID DEFAULT generateUUIDv4(),
    event_type String,
    user_id UInt64,
    session_id String,
    timestamp DateTime DEFAULT now(),
    page_url String,
    referrer String,
    user_agent String,
    ip_address String,
    country String,
    city String,
    device_type String,
    browser String,
    os String,
    properties String
) ENGINE = MergeTree()
ORDER BY (timestamp, event_type, user_id)
PARTITION BY toYYYYMM(timestamp);

-- =============================================
-- Metrics table - aggregated metrics
-- =============================================

CREATE TABLE IF NOT EXISTS metrics (
    metric_date Date,
    metric_name String,
    metric_value Float64,
    dimensions String,
    aggregation_type String DEFAULT 'sum'
) ENGINE = MergeTree()
ORDER BY (metric_date, metric_name)
PARTITION BY toYYYYMM(metric_date);

-- =============================================
-- User sessions table
-- =============================================

CREATE TABLE IF NOT EXISTS user_sessions (
    session_id String,
    user_id UInt64,
    started_at DateTime,
    ended_at Nullable(DateTime),
    duration_seconds UInt32 DEFAULT 0,
    page_views UInt32 DEFAULT 0,
    events_count UInt32 DEFAULT 0,
    first_page String,
    last_page String,
    entry_source String,
    device_type String,
    country String
) ENGINE = MergeTree()
ORDER BY (started_at, user_id)
PARTITION BY toYYYYMM(started_at);

-- =============================================
-- Page views table - detailed page analytics
-- =============================================

CREATE TABLE IF NOT EXISTS page_views (
    view_id UUID DEFAULT generateUUIDv4(),
    session_id String,
    user_id UInt64,
    page_url String,
    page_title String,
    viewed_at DateTime DEFAULT now(),
    time_on_page UInt32 DEFAULT 0,
    scroll_depth UInt8 DEFAULT 0,
    referrer String
) ENGINE = MergeTree()
ORDER BY (viewed_at, user_id)
PARTITION BY toYYYYMM(viewed_at);

-- =============================================
-- Conversions table - funnel tracking
-- =============================================

CREATE TABLE IF NOT EXISTS conversions (
    conversion_id UUID DEFAULT generateUUIDv4(),
    user_id UInt64,
    session_id String,
    conversion_type String,
    conversion_value Float64 DEFAULT 0,
    converted_at DateTime DEFAULT now(),
    attribution_source String,
    attribution_medium String,
    attribution_campaign String
) ENGINE = MergeTree()
ORDER BY (converted_at, conversion_type)
PARTITION BY toYYYYMM(converted_at);

-- =============================================
-- Product analytics table
-- =============================================

CREATE TABLE IF NOT EXISTS product_events (
    event_id UUID DEFAULT generateUUIDv4(),
    event_type String,
    user_id UInt64,
    product_id String,
    product_name String,
    category String,
    price Float64,
    quantity UInt32 DEFAULT 1,
    timestamp DateTime DEFAULT now()
) ENGINE = MergeTree()
ORDER BY (timestamp, product_id)
PARTITION BY toYYYYMM(timestamp);

-- =============================================
-- Insert sample data
-- =============================================

INSERT INTO events (event_type, user_id, session_id, page_url, country, device_type, browser) VALUES
    ('page_view', 1, 'sess_001', '/home', 'USA', 'desktop', 'Chrome'),
    ('click', 1, 'sess_001', '/products', 'USA', 'desktop', 'Chrome'),
    ('page_view', 2, 'sess_002', '/home', 'UK', 'mobile', 'Safari'),
    ('signup', 2, 'sess_002', '/signup', 'UK', 'mobile', 'Safari'),
    ('purchase', 1, 'sess_001', '/checkout', 'USA', 'desktop', 'Chrome');

INSERT INTO metrics (metric_date, metric_name, metric_value, dimensions) VALUES
    (today(), 'daily_active_users', 1250, '{"platform": "web"}'),
    (today(), 'page_views', 45000, '{"platform": "web"}'),
    (today(), 'conversions', 125, '{"type": "purchase"}'),
    (today() - 1, 'daily_active_users', 1180, '{"platform": "web"}'),
    (today() - 1, 'page_views', 42000, '{"platform": "web"}');

INSERT INTO user_sessions (session_id, user_id, started_at, duration_seconds, page_views, first_page, device_type, country) VALUES
    ('sess_001', 1, now() - INTERVAL 1 HOUR, 1800, 5, '/home', 'desktop', 'USA'),
    ('sess_002', 2, now() - INTERVAL 2 HOUR, 900, 3, '/home', 'mobile', 'UK'),
    ('sess_003', 3, now() - INTERVAL 30 MINUTE, 600, 2, '/products', 'tablet', 'Canada');
