-- sql/queries.sql
-- Data Platform Assessment - SQL Solutions
-- Author: Candidate
-- Note: Using standard SQL syntax compatible with most databases (PostgreSQL/Snowflake/BigQuery)

--------------------------------------------------------------------------------
-- T1.1: Top 5 SKUs by revenue in the last 7 days
--------------------------------------------------------------------------------
-- Assumptions:
-- - Revenue = qty * unit_price for each order_item
-- - "Last 7 days" is relative to current date (CURRENT_DATE)
-- - Only count items from orders that are 'paid' (excluding refunded/cancelled)
-- - order_ts is the timestamp we use to determine if order is in last 7 days

SELECT 
    oi.sku,
    SUM(oi.qty * oi.unit_price) AS total_revenue,
    SUM(oi.qty) AS total_units_sold,
    COUNT(DISTINCT o.order_id) AS order_count
FROM order_items oi
INNER JOIN orders o 
    ON oi.order_id = o.order_id
WHERE o.order_ts >= CURRENT_DATE - INTERVAL '7 days'
  AND o.status = 'paid'
GROUP BY oi.sku
ORDER BY total_revenue DESC
LIMIT 5;

-- EXPLAIN-style commentary:
-- 1. Join order_items with orders to filter by date and status
-- 2. The WHERE clause filters to last 7 days and paid orders only
-- 3. GROUP BY sku aggregates revenue across all matching orders
-- 4. ORDER BY total_revenue DESC + LIMIT 5 returns top performers
-- Index recommendation: orders(order_ts, status) and order_items(order_id)


--------------------------------------------------------------------------------
-- T1.2: Late-arriving orders vs 15-minute SLA
--------------------------------------------------------------------------------
-- Approach: Link events to orders via the checkout event's metadata_json.order_id
-- An order is "late" if the time between checkout event and order creation > 15 minutes
-- 
-- Event flow assumption:
-- 1. Customer triggers 'checkout' event (contains order_id in metadata_json)
-- 2. Order is created in orders table with order_ts
-- 3. SLA: order_ts should be within 15 minutes of checkout event timestamp
--
-- Late = order_ts - checkout_event_ts > 15 minutes

WITH checkout_events AS (
    -- Extract checkout events with their associated order_id from metadata
    SELECT 
        e.event_id,
        e.customer_id,
        e.ts AS checkout_ts,
        -- Cast metadata to get order_id (syntax varies by DB)
        -- PostgreSQL: (metadata_json->>'order_id')::INT
        -- Snowflake: metadata_json:order_id::INT
        -- BigQuery: CAST(JSON_EXTRACT_SCALAR(metadata_json, '$.order_id') AS INT64)
        CAST(metadata_json->>'order_id' AS INT) AS order_id
    FROM events e
    WHERE e.event_type = 'checkout'
      AND metadata_json->>'order_id' IS NOT NULL
),
order_latency AS (
    SELECT 
        o.order_id,
        o.customer_id,
        o.order_ts,
        ce.checkout_ts,
        -- Calculate latency in minutes
        EXTRACT(EPOCH FROM (o.order_ts - ce.checkout_ts)) / 60.0 AS latency_minutes,
        CASE 
            WHEN EXTRACT(EPOCH FROM (o.order_ts - ce.checkout_ts)) / 60.0 > 15 
            THEN 'LATE'
            ELSE 'ON_TIME'
        END AS sla_status
    FROM orders o
    INNER JOIN checkout_events ce 
        ON o.order_id = ce.order_id
)
SELECT 
    sla_status,
    COUNT(*) AS order_count,
    AVG(latency_minutes) AS avg_latency_minutes,
    MAX(latency_minutes) AS max_latency_minutes,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER(), 2) AS percentage
FROM order_latency
GROUP BY sla_status;

-- Detailed view of late orders:
-- SELECT * FROM order_latency WHERE sla_status = 'LATE' ORDER BY latency_minutes DESC;

-- EXPLAIN-style commentary:
-- 1. CTE extracts checkout events and parses order_id from JSON metadata
-- 2. Join with orders table on order_id to compute latency
-- 3. 15-minute threshold determines SLA breach
-- Index recommendation: events(event_type), orders(order_id)


--------------------------------------------------------------------------------
-- T1.3: DDL for fact_orders table with PK/UK, indexes, partitioning/clustering
--------------------------------------------------------------------------------
-- Design rationale:
-- - fact_orders is a fact table in a star schema for analytics
-- - Surrogate key (order_sk) as PK for warehouse flexibility
-- - Natural key (order_id) as unique constraint for deduplication
-- - Partitioned by order_date for efficient time-range queries
-- - Clustered by customer_id for customer-centric analytics

CREATE TABLE fact_orders (
    -- Surrogate key for data warehouse (auto-generated)
    order_sk            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    
    -- Natural/business key from source system
    order_id            INT NOT NULL,
    
    -- Foreign keys to dimension tables
    customer_id         INT NOT NULL,
    order_date_key      INT NOT NULL,  -- FK to dim_date (YYYYMMDD format)
    
    -- Order attributes
    order_ts            TIMESTAMP NOT NULL,
    status              VARCHAR(20) NOT NULL,
    
    -- Measures/metrics
    total_amount        DECIMAL(12, 2) NOT NULL,
    item_count          INT NOT NULL DEFAULT 0,
    
    -- Audit/metadata columns
    source_system       VARCHAR(50) DEFAULT 'orders_csv',
    loaded_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Unique constraint on natural key to prevent duplicates
    CONSTRAINT uk_fact_orders_order_id UNIQUE (order_id)
);

-- Indexes for common query patterns:

-- 1. Customer analytics: revenue per customer, order history
CREATE INDEX idx_fact_orders_customer_id ON fact_orders(customer_id);

-- 2. Time-based queries: daily/weekly/monthly aggregations
CREATE INDEX idx_fact_orders_order_date_key ON fact_orders(order_date_key);

-- 3. Status filtering: paid vs refunded analysis
CREATE INDEX idx_fact_orders_status ON fact_orders(status);

-- 4. Composite index for common filter + group patterns
CREATE INDEX idx_fact_orders_date_customer ON fact_orders(order_date_key, customer_id);

-- PARTITIONING & CLUSTERING NOTES:
--------------------------------------------------------------------------------
-- PARTITIONING STRATEGY (by order_date_key or order_ts):
-- - Range partition by month: PARTITION BY RANGE (order_date_key)
-- - Benefits: 
--   * Query pruning for date-range filters (last 7 days, MTD, etc.)
--   * Efficient data retention/archival (drop old partitions)
--   * Parallel query execution across partitions
-- - Example (PostgreSQL):
--   CREATE TABLE fact_orders (...) PARTITION BY RANGE (order_date_key);
--   CREATE TABLE fact_orders_202501 PARTITION OF fact_orders 
--       FOR VALUES FROM (20250101) TO (20250201);
--
-- CLUSTERING STRATEGY:
-- - Snowflake: CLUSTER BY (order_date_key, customer_id)
-- - BigQuery: CLUSTER BY customer_id (with date partition)
-- - Benefits:
--   * Co-locates related rows for faster scans
--   * Reduces IO for customer-centric queries
--   * Works with partition pruning for optimal performance
--
-- MATERIALIZED VIEW consideration:
-- For heavy aggregation workloads, consider a materialized view:
-- CREATE MATERIALIZED VIEW mv_daily_revenue AS
-- SELECT order_date_key, customer_id, SUM(total_amount) AS revenue
-- FROM fact_orders GROUP BY 1, 2;
--------------------------------------------------------------------------------
