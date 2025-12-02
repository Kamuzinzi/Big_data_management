-- Data Warehouse Star Schema
-- Database: lg_customer_service_warehouse (or separate schema)

-- Drop existing tables
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS fact_service_interactions;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_agent;
DROP TABLE IF EXISTS dim_service_type;
DROP TABLE IF EXISTS dim_location;
SET FOREIGN_KEY_CHECKS = 1;

-- Dimension: Date
CREATE TABLE dim_date (
    date_key INT PRIMARY KEY,
    date DATE NOT NULL,
    day_name VARCHAR(20),
    day_of_week INT,
    week_number INT,
    month_number INT,
    month_name VARCHAR(20),
    quarter INT,
    year INT,
    year_week VARCHAR(10),
    year_month VARCHAR(10),
    is_weekend BOOLEAN,
    INDEX idx_date (date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Dimension: Customer
CREATE TABLE dim_customer (
    customer_key INT AUTO_INCREMENT PRIMARY KEY,
    customer_id VARCHAR(50),
    end_user_code VARCHAR(50),
    contact_point VARCHAR(50),
    state VARCHAR(10),
    zip_code VARCHAR(10),
    customer_segment VARCHAR(50),
    INDEX idx_customer_id (customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Dimension: Product
CREATE TABLE dim_product (
    product_key INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT,
    model_code VARCHAR(50),
    serial_no VARCHAR(50),
    product_group VARCHAR(100),
    service_product_name VARCHAR(200),
    product_category VARCHAR(100),
    warranty_status VARCHAR(50),
    purchase_date DATE,
    product_age_days INT,
    INDEX idx_product_id (product_id),
    INDEX idx_model (model_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Dimension: Agent
CREATE TABLE dim_agent (
    agent_key INT AUTO_INCREMENT PRIMARY KEY,
    agent_id INT,
    agent_name VARCHAR(200),
    agent_user_id VARCHAR(50),
    vendor VARCHAR(100),
    department VARCHAR(100),
    supervisor VARCHAR(200),
    manager VARCHAR(200),
    INDEX idx_agent_id (agent_id),
    INDEX idx_vendor (vendor)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Dimension: Service Type
CREATE TABLE dim_service_type (
    service_type_key INT AUTO_INCREMENT PRIMARY KEY,
    service_type VARCHAR(20), -- 'Call' or 'Repair'
    call_code VARCHAR(50),
    call_code_level1 VARCHAR(200),
    call_code_level2 VARCHAR(200),
    symptom VARCHAR(200),
    symptom_sub VARCHAR(200),
    repair_code VARCHAR(50),
    repair_description VARCHAR(200),
    INDEX idx_service_type (service_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Dimension: Location
CREATE TABLE dim_location (
    location_key INT AUTO_INCREMENT PRIMARY KEY,
    state VARCHAR(10),
    zip_code VARCHAR(10),
    city VARCHAR(100),
    region VARCHAR(50),
    INDEX idx_state (state),
    INDEX idx_zip (zip_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Fact Table: Service Interactions
CREATE TABLE fact_service_interactions (
    fact_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    date_key INT,
    customer_key INT,
    product_key INT,
    agent_key INT,
    service_type_key INT,
    location_key INT,
    interaction_id VARCHAR(50),
    repair_id VARCHAR(50),
    nps_score INT,
    nps_category VARCHAR(50),
    csr_value INT,
    warranty_status VARCHAR(50),
    service_type VARCHAR(20), -- 'Call' or 'Repair'
    -- Additional attributes from operational tables (denormalized for performance)
    -- Call Center specific
    media_type VARCHAR(50),
    company_code VARCHAR(10),
    cic_group_name VARCHAR(200),
    -- Field Service specific
    channel VARCHAR(100),
    channel_code VARCHAR(50),
    division_name VARCHAR(100),
    division_code VARCHAR(10),
    -- Common attributes
    quarter VARCHAR(10),  -- Denormalized for easier filtering
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    FOREIGN KEY (customer_key) REFERENCES dim_customer(customer_key),
    FOREIGN KEY (product_key) REFERENCES dim_product(product_key),
    FOREIGN KEY (agent_key) REFERENCES dim_agent(agent_key),
    FOREIGN KEY (service_type_key) REFERENCES dim_service_type(service_type_key),
    FOREIGN KEY (location_key) REFERENCES dim_location(location_key),
    INDEX idx_date (date_key),
    INDEX idx_customer (customer_key),
    INDEX idx_product (product_key),
    INDEX idx_agent (agent_key),
    INDEX idx_nps (nps_score),
    INDEX idx_media_type (media_type),
    INDEX idx_company_code (company_code),
    INDEX idx_channel (channel),
    INDEX idx_division (division_name),
    INDEX idx_quarter (quarter)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Sample Analytical Queries

-- 1. NPS by Product Category
/*
SELECT 
    dp.product_group,
    dp.service_product_name,
    AVG(f.nps_score) as avg_nps,
    COUNT(*) as interaction_count,
    SUM(CASE WHEN f.nps_category = 'Promoter' THEN 1 ELSE 0 END) as promoters,
    SUM(CASE WHEN f.nps_category = 'Detractor' THEN 1 ELSE 0 END) as detractors
FROM fact_service_interactions f
JOIN dim_product dp ON f.product_key = dp.product_key
WHERE f.nps_score IS NOT NULL
GROUP BY dp.product_group, dp.service_product_name
ORDER BY avg_nps DESC;
*/

-- 2. Agent Performance
/*
SELECT 
    da.agent_name,
    da.vendor,
    AVG(f.nps_score) as avg_nps,
    COUNT(DISTINCT f.customer_key) as customers_served,
    COUNT(*) as total_interactions
FROM fact_service_interactions f
JOIN dim_agent da ON f.agent_key = da.agent_key
WHERE f.nps_score IS NOT NULL
GROUP BY da.agent_name, da.vendor
HAVING COUNT(*) >= 10
ORDER BY avg_nps DESC;
*/

-- 3. Customer Journey Analysis
/*
SELECT 
    dc.customer_id,
    COUNT(DISTINCT CASE WHEN f.service_type = 'Call' THEN f.fact_id END) as call_count,
    COUNT(DISTINCT CASE WHEN f.service_type = 'Repair' THEN f.fact_id END) as repair_count,
    AVG(f.nps_score) as avg_nps,
    MIN(dd.date) as first_interaction,
    MAX(dd.date) as last_interaction
FROM fact_service_interactions f
JOIN dim_customer dc ON f.customer_key = dc.customer_key
JOIN dim_date dd ON f.date_key = dd.date_key
GROUP BY dc.customer_id
HAVING call_count > 0 AND repair_count > 0
ORDER BY call_count + repair_count DESC;
*/

-- 4. Product Issue Patterns
/*
SELECT 
    dp.model_code,
    dp.service_product_name,
    dst.symptom,
    COUNT(*) as issue_count,
    AVG(f.nps_score) as avg_nps
FROM fact_service_interactions f
JOIN dim_product dp ON f.product_key = dp.product_key
JOIN dim_service_type dst ON f.service_type_key = dst.service_type_key
WHERE dst.symptom IS NOT NULL
GROUP BY dp.model_code, dp.service_product_name, dst.symptom
ORDER BY issue_count DESC
LIMIT 20;
*/

-- 5. Monthly NPS Trends
/*
SELECT 
    dd.year,
    dd.month_name,
    AVG(f.nps_score) as avg_nps,
    COUNT(*) as total_interactions,
    SUM(CASE WHEN f.nps_category = 'Promoter' THEN 1 ELSE 0 END) as promoters,
    SUM(CASE WHEN f.nps_category = 'Detractor' THEN 1 ELSE 0 END) as detractors
FROM fact_service_interactions f
JOIN dim_date dd ON f.date_key = dd.date_key
WHERE f.nps_score IS NOT NULL
GROUP BY dd.year, dd.month_name, dd.month_number
ORDER BY dd.year, dd.month_number;
*/



