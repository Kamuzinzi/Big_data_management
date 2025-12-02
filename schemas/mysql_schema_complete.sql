-- Complete MySQL Schema for LG Customer Service Data
-- Database: lg_customer_service
-- This is the COMPLETE schema with all columns - use this for fresh starts
-- All columns are included from the start (no updates needed)

USE lg_customer_service;

-- Drop existing tables (if recreating)
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS survey_responses;
DROP TABLE IF EXISTS survey_questions;
DROP TABLE IF EXISTS service_interactions;
DROP TABLE IF EXISTS repairs;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS agents;
DROP TABLE IF EXISTS call_codes;
DROP TABLE IF EXISTS repair_codes;
SET FOREIGN_KEY_CHECKS = 1;

-- 1. Customers Table
CREATE TABLE customers (
    customer_id VARCHAR(50) PRIMARY KEY,
    end_user_code VARCHAR(50),
    contact_point VARCHAR(50),
    state VARCHAR(10),
    zip_code VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_end_user (end_user_code),
    INDEX idx_state (state)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 2. Products Table
CREATE TABLE products (
    product_id INT AUTO_INCREMENT PRIMARY KEY,
    model_code VARCHAR(50),
    serial_no VARCHAR(50),
    product_group VARCHAR(100),
    service_product_name VARCHAR(200),
    product_category VARCHAR(100),
    purchase_date DATE,
    warranty_status VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_serial (serial_no),
    INDEX idx_model (model_code),
    INDEX idx_product_group (product_group)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 3. Agents Table
CREATE TABLE agents (
    agent_id INT AUTO_INCREMENT PRIMARY KEY,
    agent_user_id VARCHAR(50),
    agent_name VARCHAR(200),
    vendor VARCHAR(100),
    department VARCHAR(100),
    supervisor VARCHAR(200),
    manager VARCHAR(200),
    som VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_vendor (vendor),
    INDEX idx_department (department)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 4. Call Codes Lookup Table (stores call code descriptions)
-- NOTE: This is a LOOKUP table, not a fact table
-- The actual call data is in service_interactions table
CREATE TABLE call_codes (
    call_code_id INT AUTO_INCREMENT PRIMARY KEY,
    call_code VARCHAR(50) UNIQUE,
    description_level1 VARCHAR(200),
    description_level2 VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_call_code (call_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 5. Service Interactions (Call Center) Table
-- Includes all columns from the start (quarter, media_type, company_code, etc.)
CREATE TABLE service_interactions (
    interaction_id VARCHAR(50) PRIMARY KEY,
    customer_id VARCHAR(50),
    product_id INT,
    agent_id INT,
    interaction_date DATE,
    completion_date DATE,
    quarter VARCHAR(10),  -- For time-based analysis (can be derived but kept for performance)
    call_code VARCHAR(50),
    symptom VARCHAR(200),
    symptom_sub VARCHAR(200),
    warranty_status VARCHAR(50),
    gsfs_id VARCHAR(50),
    -- Tableau analysis columns (non-derivable)
    media_type VARCHAR(50),
    company_code VARCHAR(10),
    cic_group_name VARCHAR(200),
    end_user_type VARCHAR(100),
    completion_type VARCHAR(50),
    cnn_completion_flag VARCHAR(10),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE SET NULL,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL,
    FOREIGN KEY (agent_id) REFERENCES agents(agent_id) ON DELETE SET NULL,
    FOREIGN KEY (call_code) REFERENCES call_codes(call_code) ON DELETE SET NULL,
    INDEX idx_date (interaction_date),
    INDEX idx_customer (customer_id),
    INDEX idx_product (product_id),
    INDEX idx_agent (agent_id),
    INDEX idx_quarter (quarter),
    INDEX idx_media_type (media_type),
    INDEX idx_company_code (company_code),
    INDEX idx_cic_group_name (cic_group_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 6. Repair Codes Lookup Table
CREATE TABLE repair_codes (
    repair_code_id INT AUTO_INCREMENT PRIMARY KEY,
    repair_code VARCHAR(50) UNIQUE,
    repair_description VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 7. Repairs (Field Service) Table
-- Includes all columns from the start (quarter, repair_description, channel, etc.)
CREATE TABLE repairs (
    repair_id VARCHAR(50) PRIMARY KEY,
    gsfs_receipt_no VARCHAR(50) UNIQUE,
    product_id INT,
    repair_date DATE,
    quarter VARCHAR(10),  -- For time-based analysis
    repair_code VARCHAR(50),
    repair_description VARCHAR(200),  -- Denormalized for easier queries
    symptom VARCHAR(500),
    service_type_code VARCHAR(10),
    -- Tableau analysis columns (non-derivable)
    channel VARCHAR(100),
    channel_code VARCHAR(50),
    channel_use VARCHAR(100),
    division_name VARCHAR(100),
    division_code VARCHAR(10),
    company_code VARCHAR(10),
    rtat_3d_city VARCHAR(100),
    warranty_type VARCHAR(50),
    subsidiary_warranty_type VARCHAR(50),
    svc_engineer_code VARCHAR(50),
    svc_engineer_name VARCHAR(200),
    rsm VARCHAR(200),
    asm VARCHAR(200),
    kpi_category1 VARCHAR(50),
    sks_flag VARCHAR(10),
    s_s_flag VARCHAR(50),
    ship_to_code VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL,
    FOREIGN KEY (repair_code) REFERENCES repair_codes(repair_code) ON DELETE SET NULL,
    INDEX idx_date (repair_date),
    INDEX idx_product (product_id),
    INDEX idx_gsfs (gsfs_receipt_no),
    INDEX idx_quarter (quarter),
    INDEX idx_channel (channel),
    INDEX idx_division_name (division_name),
    INDEX idx_company_code (company_code),
    INDEX idx_svc_engineer_code (svc_engineer_code),
    INDEX idx_warranty_type (warranty_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 8. Survey Questions Table (Metadata from Excel file)
-- Stores question definitions for both CC and FS surveys
CREATE TABLE survey_questions (
    question_id INT AUTO_INCREMENT PRIMARY KEY,
    question_no INT NOT NULL,
    question_text TEXT NOT NULL,
    survey_type VARCHAR(10) NOT NULL, -- 'CC' or 'FS'
    answer_type VARCHAR(50), -- 'numeric_scale', 'multiple_choice', 'yes_no', 'text'
    answer_options JSON, -- Store answer codes/options as JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uk_question (question_no, survey_type),
    INDEX idx_survey_type (survey_type),
    INDEX idx_question_no (question_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 9. Survey Responses Table (Detailed responses)
-- Includes all columns from the start (quarter, FS-specific columns, etc.)
CREATE TABLE survey_responses (
    response_id INT AUTO_INCREMENT PRIMARY KEY,
    interaction_id VARCHAR(50), -- Links to service_interactions (CC)
    repair_id VARCHAR(50), -- Links to repairs (FS)
    question_id INT NOT NULL, -- Links to survey_questions
    question_no INT, -- Denormalized for easier queries
    answer_code VARCHAR(50),
    answer_desc TEXT,
    nps_score INT, -- For NPS questions (0-10)
    nps_category VARCHAR(50), -- Promoter/Detractor/Passive
    csr_value INT,
    survey_date DATE,
    quarter VARCHAR(10),  -- For time-based analysis
    -- FS-specific columns (NULL for CC surveys, populated for FS surveys)
    channel VARCHAR(100),
    channel_code VARCHAR(50),
    division_name VARCHAR(100),
    company_code VARCHAR(10),
    rtat_3d_city VARCHAR(100),
    warranty_type VARCHAR(50),
    svc_engineer_code VARCHAR(50),
    kpi_category1 VARCHAR(50),
    rsm VARCHAR(200),
    asm VARCHAR(200),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (interaction_id) REFERENCES service_interactions(interaction_id) ON DELETE CASCADE,
    FOREIGN KEY (repair_id) REFERENCES repairs(repair_id) ON DELETE CASCADE,
    FOREIGN KEY (question_id) REFERENCES survey_questions(question_id) ON DELETE RESTRICT,
    INDEX idx_interaction (interaction_id),
    INDEX idx_repair (repair_id),
    INDEX idx_question (question_id),
    INDEX idx_question_no (question_no),
    INDEX idx_nps (nps_score),
    INDEX idx_category (nps_category),
    INDEX idx_quarter (quarter),
    INDEX idx_channel_sr (channel),
    INDEX idx_company_code_sr (company_code),
    INDEX idx_division_name_sr (division_name),
    -- Ensure either interaction_id or repair_id is set, but not both
    CONSTRAINT chk_survey_source CHECK (
        (interaction_id IS NOT NULL AND repair_id IS NULL) OR
        (interaction_id IS NULL AND repair_id IS NOT NULL)
    )
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Optional: Customer Journey Table (for linking CC to FS)
-- Only create if you want to track customers across both systems
-- Can be populated via ETL or views
CREATE TABLE IF NOT EXISTS customer_journey (
    journey_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id VARCHAR(50),
    product_id INT,
    first_interaction_date DATE,
    last_interaction_date DATE,
    total_calls INT DEFAULT 0,
    total_repairs INT DEFAULT 0,
    avg_nps_score DECIMAL(5,2),
    journey_status VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE SET NULL,
    INDEX idx_customer (customer_id),
    INDEX idx_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================================
-- NOTES:
-- ============================================================================
-- 
-- 1. All columns are included from the start - no ALTER TABLE needed
-- 2. Time dimensions (year, year_month, year_week, day_of_week) are NOT stored
--    because they can be derived from date columns using SQL functions
-- 3. Quarter is included for performance (can be derived but stored for speed)
-- 4. All non-derivable categorical attributes are included
-- 5. Respects normalization (3NF) - no redundant data storage
--
-- ============================================================================

-- Sample queries for verification
-- SELECT COUNT(*) FROM customers;
-- SELECT COUNT(*) FROM products;
-- SELECT COUNT(*) FROM service_interactions;
-- SELECT COUNT(*) FROM repairs;
-- SELECT COUNT(*) FROM survey_questions;
-- SELECT COUNT(*) FROM survey_responses;



