#!/usr/bin/env python3
"""
Build Data Warehouse - Star Schema ETL
Populates warehouse tables from operational database
"""

import sys
import os
from datetime import datetime, timedelta
import pymysql
from pymysql.cursors import DictCursor

# Add parent directory to path to import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from config import RDS_ENDPOINT, RDS_USER, RDS_PASSWORD, RDS_DATABASE, RDS_PORT

def get_connection():
    """Create MySQL connection"""
    return pymysql.connect(
        host=RDS_ENDPOINT,
        user=RDS_USER,
        password=RDS_PASSWORD,
        database=RDS_DATABASE,
        port=RDS_PORT,
        cursorclass=DictCursor,
        charset='utf8mb4'
    )

def populate_dim_date(conn):
    """Populate date dimension with all dates from service_interactions and repairs"""
    print("\n📅 Populating dim_date...")
    
    cursor = conn.cursor()
    
    # Get all unique dates from service_interactions and repairs
    cursor.execute("""
        SELECT DISTINCT interaction_date as date_val FROM service_interactions WHERE interaction_date IS NOT NULL
        UNION
        SELECT DISTINCT repair_date as date_val FROM repairs WHERE repair_date IS NOT NULL
        UNION
        SELECT DISTINCT survey_date as date_val FROM survey_responses WHERE survey_date IS NOT NULL
        ORDER BY date_val
    """)
    
    dates = [row['date_val'] for row in cursor.fetchall()]
    
    if not dates:
        print("⚠️  No dates found in source data")
        return
    
    # Generate date dimension records
    date_records = []
    for date_val in dates:
        if isinstance(date_val, str):
            date_val = datetime.strptime(date_val, '%Y-%m-%d').date()
        
        date_key = int(date_val.strftime('%Y%m%d'))
        day_name = date_val.strftime('%A')
        day_of_week = date_val.weekday() + 1  # 1 = Monday, 7 = Sunday
        week_number = date_val.isocalendar()[1]
        month_number = date_val.month
        month_name = date_val.strftime('%B')
        quarter = (date_val.month - 1) // 3 + 1
        year = date_val.year
        year_week = f"{year}-W{week_number:02d}"
        year_month = f"{year}-{month_number:02d}"
        is_weekend = 1 if day_of_week in [6, 7] else 0
        
        date_records.append((
            date_key, date_val, day_name, day_of_week, week_number,
            month_number, month_name, quarter, year, year_week, year_month, is_weekend
        ))
    
    # Insert date records (ignore duplicates)
    insert_sql = """
        INSERT IGNORE INTO dim_date 
        (date_key, date, day_name, day_of_week, week_number, month_number, 
         month_name, quarter, year, year_week, year_month, is_weekend)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    
    cursor.executemany(insert_sql, date_records)
    conn.commit()
    
    print(f"✅ Inserted {len(date_records)} date records")

def populate_dim_customer(conn):
    """Populate customer dimension from customers table"""
    print("\n👥 Populating dim_customer...")
    
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO dim_customer 
        (customer_id, end_user_code, contact_point, state, zip_code, customer_segment)
        SELECT 
            customer_id,
            end_user_code,
            contact_point,
            state,
            zip_code,
            NULL as customer_segment  -- Can be calculated later based on behavior
        FROM customers
        ON DUPLICATE KEY UPDATE
            end_user_code = VALUES(end_user_code),
            contact_point = VALUES(contact_point),
            state = VALUES(state),
            zip_code = VALUES(zip_code)
    """)
    
    conn.commit()
    count = cursor.rowcount
    print(f"✅ Inserted/updated {count} customer records")

def populate_dim_product(conn):
    """Populate product dimension from products table"""
    print("\n📦 Populating dim_product...")
    
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO dim_product 
        (product_id, model_code, serial_no, product_group, service_product_name, 
         product_category, warranty_status, purchase_date, product_age_days)
        SELECT 
            product_id,
            model_code,
            serial_no,
            product_group,
            service_product_name,
            product_category,
            warranty_status,
            purchase_date,
            CASE 
                WHEN purchase_date IS NOT NULL 
                THEN DATEDIFF(CURDATE(), purchase_date)
                ELSE NULL
            END as product_age_days
        FROM products
        ON DUPLICATE KEY UPDATE
            model_code = VALUES(model_code),
            serial_no = VALUES(serial_no),
            product_group = VALUES(product_group),
            service_product_name = VALUES(service_product_name),
            product_category = VALUES(product_category),
            warranty_status = VALUES(warranty_status),
            purchase_date = VALUES(purchase_date),
            product_age_days = VALUES(product_age_days)
    """)
    
    conn.commit()
    count = cursor.rowcount
    print(f"✅ Inserted/updated {count} product records")

def populate_dim_agent(conn):
    """Populate agent dimension from agents table"""
    print("\n👤 Populating dim_agent...")
    
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO dim_agent 
        (agent_id, agent_name, agent_user_id, vendor, department, supervisor, manager)
        SELECT 
            agent_id,
            agent_name,
            agent_user_id,
            vendor,
            department,
            supervisor,
            manager
        FROM agents
        ON DUPLICATE KEY UPDATE
            agent_name = VALUES(agent_name),
            agent_user_id = VALUES(agent_user_id),
            vendor = VALUES(vendor),
            department = VALUES(department),
            supervisor = VALUES(supervisor),
            manager = VALUES(manager)
    """)
    
    conn.commit()
    count = cursor.rowcount
    print(f"✅ Inserted/updated {count} agent records")

def populate_dim_service_type(conn):
    """Populate service type dimension from call_codes and repair_codes"""
    print("\n🔧 Populating dim_service_type...")
    
    cursor = conn.cursor()
    
    # Insert Call service types
    cursor.execute("""
        INSERT INTO dim_service_type 
        (service_type, call_code, call_code_level1, call_code_level2, symptom, symptom_sub, repair_code, repair_description)
        SELECT DISTINCT
            'Call' as service_type,
            cc.call_code,
            cc.description_level1 as call_code_level1,
            cc.description_level2 as call_code_level2,
            si.symptom,
            si.symptom_sub,
            NULL as repair_code,
            NULL as repair_description
        FROM call_codes cc
        LEFT JOIN service_interactions si ON cc.call_code = si.call_code
        WHERE cc.call_code IS NOT NULL
        ON DUPLICATE KEY UPDATE
            call_code_level1 = VALUES(call_code_level1),
            call_code_level2 = VALUES(call_code_level2),
            symptom = VALUES(symptom),
            symptom_sub = VALUES(symptom_sub)
    """)
    
    call_count = cursor.rowcount
    
    # Insert Repair service types
    cursor.execute("""
        INSERT INTO dim_service_type 
        (service_type, call_code, call_code_level1, call_code_level2, symptom, symptom_sub, repair_code, repair_description)
        SELECT DISTINCT
            'Repair' as service_type,
            NULL as call_code,
            NULL as call_code_level1,
            NULL as call_code_level2,
            r.symptom,
            NULL as symptom_sub,
            r.repair_code,
            rc.repair_description
        FROM repairs r
        LEFT JOIN repair_codes rc ON r.repair_code = rc.repair_code
        WHERE r.repair_code IS NOT NULL
        ON DUPLICATE KEY UPDATE
            symptom = VALUES(symptom),
            repair_code = VALUES(repair_code),
            repair_description = VALUES(repair_description)
    """)
    
    repair_count = cursor.rowcount
    
    conn.commit()
    print(f"✅ Inserted/updated {call_count} Call service types and {repair_count} Repair service types")

def populate_dim_location(conn):
    """Populate location dimension from customer locations"""
    print("\n📍 Populating dim_location...")
    
    cursor = conn.cursor()
    
    cursor.execute("""
        INSERT INTO dim_location 
        (state, zip_code, city, region)
        SELECT DISTINCT
            state,
            zip_code,
            NULL as city,  -- Can be enriched later if city data available
            CASE 
                WHEN state IN ('CA', 'OR', 'WA', 'AK', 'HI', 'NV', 'ID', 'MT', 'WY', 'UT', 'CO', 'AZ', 'NM') THEN 'West'
                WHEN state IN ('ND', 'SD', 'NE', 'KS', 'MN', 'IA', 'MO', 'WI', 'IL', 'MI', 'IN', 'OH') THEN 'Midwest'
                WHEN state IN ('TX', 'OK', 'AR', 'LA', 'MS', 'AL', 'TN', 'KY', 'WV', 'VA', 'NC', 'SC', 'GA', 'FL') THEN 'South'
                WHEN state IN ('ME', 'NH', 'VT', 'MA', 'RI', 'CT', 'NY', 'NJ', 'PA', 'DE', 'MD', 'DC') THEN 'Northeast'
                ELSE 'Other'
            END as region
        FROM customers
        WHERE state IS NOT NULL AND zip_code IS NOT NULL
        ON DUPLICATE KEY UPDATE
            city = VALUES(city),
            region = VALUES(region)
    """)
    
    conn.commit()
    count = cursor.rowcount
    print(f"✅ Inserted/updated {count} location records")

def get_nps_category(nps_score):
    """Calculate NPS category from score"""
    if nps_score is None:
        return None
    if nps_score >= 9:
        return 'Promoter'
    elif nps_score >= 7:
        return 'Passive'
    else:
        return 'Detractor'

def populate_fact_service_interactions(conn):
    """Populate fact table from service_interactions and repairs"""
    print("\n📊 Populating fact_service_interactions...")
    
    cursor = conn.cursor()
    
    # First, clear existing fact data (optional - comment out if you want incremental loads)
    # cursor.execute("TRUNCATE TABLE fact_service_interactions")
    # conn.commit()
    
    # Process Call Center interactions (service_interactions)
    print("  Processing Call Center interactions...")
    
    cursor.execute("""
        INSERT INTO fact_service_interactions 
        (date_key, customer_key, product_key, agent_key, service_type_key, location_key,
         interaction_id, repair_id, nps_score, nps_category, csr_value, warranty_status, service_type,
         media_type, company_code, cic_group_name, channel, channel_code, division_name, division_code, quarter)
        SELECT DISTINCT
            dd.date_key,
            dc.customer_key,
            dp.product_key,
            da.agent_key,
            dst.service_type_key,
            dl.location_key,
            si.interaction_id,
            NULL as repair_id,
            sr.nps_score,
            CASE 
                WHEN sr.nps_score >= 9 THEN 'Promoter'
                WHEN sr.nps_score >= 7 THEN 'Passive'
                WHEN sr.nps_score IS NOT NULL THEN 'Detractor'
                ELSE NULL
            END as nps_category,
            sr.csr_value,
            si.warranty_status,
            'Call' as service_type,
            si.media_type,
            si.company_code,
            si.cic_group_name,
            NULL as channel,
            NULL as channel_code,
            NULL as division_name,
            NULL as division_code,
            si.quarter
        FROM service_interactions si
        INNER JOIN dim_date dd ON si.interaction_date = dd.date
        INNER JOIN dim_customer dc ON si.customer_id = dc.customer_id
        LEFT JOIN dim_product dp ON si.product_id = dp.product_id
        LEFT JOIN dim_agent da ON si.agent_id = da.agent_id
        LEFT JOIN dim_location dl ON si.state = dl.state AND (si.zip_code = dl.zip_code OR (si.zip_code IS NULL AND dl.zip_code IS NULL))
        LEFT JOIN dim_service_type dst ON si.call_code = dst.call_code AND dst.service_type = 'Call'
        LEFT JOIN survey_responses sr ON si.interaction_id = sr.interaction_id 
            AND sr.question_no = 1  -- Assuming question 1 is NPS
        WHERE si.interaction_id IS NOT NULL
        ON DUPLICATE KEY UPDATE
            nps_score = VALUES(nps_score),
            nps_category = VALUES(nps_category),
            csr_value = VALUES(csr_value),
            warranty_status = VALUES(warranty_status),
            media_type = VALUES(media_type),
            company_code = VALUES(company_code),
            cic_group_name = VALUES(cic_group_name),
            quarter = VALUES(quarter)
    """)
    
    call_count = cursor.rowcount
    print(f"  ✅ Inserted/updated {call_count} Call interactions")
    
    # Process Field Service repairs
    print("  Processing Field Service repairs...")
    
    cursor.execute("""
        INSERT INTO fact_service_interactions 
        (date_key, customer_key, product_key, agent_key, service_type_key, location_key,
         interaction_id, repair_id, nps_score, nps_category, csr_value, warranty_status, service_type,
         media_type, company_code, cic_group_name, channel, channel_code, division_name, division_code, quarter)
        SELECT DISTINCT
            dd.date_key,
            NULL as customer_key,  -- Repairs may not have direct customer link
            dp.product_key,
            NULL as agent_key,  -- Repairs use service engineers, not agents
            dst.service_type_key,
            NULL as location_key,  -- Can be enriched if customer location available
            NULL as interaction_id,
            r.repair_id,
            sr.nps_score,
            CASE 
                WHEN sr.nps_score >= 9 THEN 'Promoter'
                WHEN sr.nps_score >= 7 THEN 'Passive'
                WHEN sr.nps_score IS NOT NULL THEN 'Detractor'
                ELSE NULL
            END as nps_category,
            sr.csr_value,
            r.warranty_type as warranty_status,
            'Repair' as service_type,
            NULL as media_type,
            r.company_code,
            NULL as cic_group_name,
            r.channel,
            r.channel_code,
            r.division_name,
            r.division_code,
            r.quarter
        FROM repairs r
        INNER JOIN dim_date dd ON r.repair_date = dd.date
        LEFT JOIN dim_product dp ON r.product_id = dp.product_id
        LEFT JOIN dim_service_type dst ON r.repair_code = dst.repair_code AND dst.service_type = 'Repair'
        LEFT JOIN survey_responses sr ON r.repair_id = sr.repair_id 
            AND sr.question_no = 1  -- Assuming question 1 is NPS
        WHERE r.repair_id IS NOT NULL
        ON DUPLICATE KEY UPDATE
            nps_score = VALUES(nps_score),
            nps_category = VALUES(nps_category),
            csr_value = VALUES(csr_value),
            warranty_status = VALUES(warranty_status),
            company_code = VALUES(company_code),
            channel = VALUES(channel),
            channel_code = VALUES(channel_code),
            division_name = VALUES(division_name),
            division_code = VALUES(division_code),
            quarter = VALUES(quarter)
    """)
    
    repair_count = cursor.rowcount
    print(f"  ✅ Inserted/updated {repair_count} Repair interactions")
    
    conn.commit()
    total_count = call_count + repair_count
    print(f"✅ Total fact records: {total_count}")

def verify_warehouse(conn):
    """Verify warehouse data"""
    print("\n🔍 Verifying warehouse data...")
    
    cursor = conn.cursor()
    
    # Count records in each table
    tables = [
        'dim_date', 'dim_customer', 'dim_product', 'dim_agent', 
        'dim_service_type', 'dim_location', 'fact_service_interactions'
    ]
    
    print("\n📊 Warehouse Statistics:")
    print("-" * 60)
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) as count FROM {table}")
        count = cursor.fetchone()['count']
        print(f"  {table:30s}: {count:>10,}")
    
    # Check fact table with NPS
    cursor.execute("""
        SELECT 
            COUNT(*) as total,
            COUNT(nps_score) as with_nps,
            AVG(nps_score) as avg_nps,
            SUM(CASE WHEN nps_category = 'Promoter' THEN 1 ELSE 0 END) as promoters,
            SUM(CASE WHEN nps_category = 'Detractor' THEN 1 ELSE 0 END) as detractors
        FROM fact_service_interactions
    """)
    
    stats = cursor.fetchone()
    print("\n📈 Fact Table Statistics:")
    print("-" * 60)
    print(f"  Total interactions      : {stats['total']:>10,}")
    print(f"  With NPS scores         : {stats['with_nps']:>10,}")
    if stats['avg_nps']:
        print(f"  Average NPS             : {stats['avg_nps']:>10.2f}")
    print(f"  Promoters               : {stats['promoters']:>10,}")
    print(f"  Detractors              : {stats['detractors']:>10,}")
    
    if stats['with_nps'] > 0:
        nps = ((stats['promoters'] - stats['detractors']) / stats['with_nps']) * 100
        print(f"  Net Promoter Score (NPS) : {nps:>10.2f}%")

def main():
    """Main ETL process"""
    print("=" * 60)
    print("🏗️  Building Data Warehouse - Star Schema ETL")
    print("=" * 60)
    
    conn = None
    try:
        conn = get_connection()
        print(f"✅ Connected to {RDS_DATABASE}")
        
        # Check if warehouse tables exist
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES LIKE 'dim_%'")
        dim_tables = cursor.fetchall()
        
        if not dim_tables:
            print("\n⚠️  Warning: Warehouse tables not found!")
            print("   Please run warehouse_schema.sql first to create the tables.")
            return
        
        # Populate dimensions first (required for fact table foreign keys)
        populate_dim_date(conn)
        populate_dim_customer(conn)
        populate_dim_product(conn)
        populate_dim_agent(conn)
        populate_dim_service_type(conn)
        populate_dim_location(conn)
        
        # Populate fact table last
        populate_fact_service_interactions(conn)
        
        # Verify warehouse
        verify_warehouse(conn)
        
        print("\n" + "=" * 60)
        print("✅ Warehouse build completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    finally:
        if conn:
            conn.close()
            print("\n🔌 Connection closed")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

