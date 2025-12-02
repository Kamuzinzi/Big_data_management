#!/usr/bin/env python3
"""
Create Warehouse Schema
Executes warehouse_schema.sql to create warehouse tables
"""

import sys
import os
import pymysql

# Add parent directory to path to import config
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from config import RDS_ENDPOINT, RDS_USER, RDS_PASSWORD, RDS_DATABASE, RDS_PORT

def main():
    """Create warehouse schema"""
    print("=" * 60)
    print("📋 Creating Data Warehouse Schema")
    print("=" * 60)
    
    # Read warehouse schema SQL file
    schema_file = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        'schemas',
        'warehouse_schema.sql'
    )
    
    if not os.path.exists(schema_file):
        print(f"❌ Error: Schema file not found: {schema_file}")
        return 1
    
    print(f"📄 Reading schema file: {schema_file}")
    
    with open(schema_file, 'r', encoding='utf-8') as f:
        schema_sql = f.read()
    
    # Connect to database
    try:
        conn = pymysql.connect(
            host=RDS_ENDPOINT,
            user=RDS_USER,
            password=RDS_PASSWORD,
            database=RDS_DATABASE,
            port=RDS_PORT,
            charset='utf8mb4'
        )
        print(f"✅ Connected to {RDS_DATABASE}")
        
        cursor = conn.cursor()
        
        # Execute schema SQL (split by semicolon, but handle multi-line statements)
        # For simplicity, execute the entire script
        print("🔨 Executing schema creation...")
        
        # Split by semicolon, but be careful with comments
        statements = []
        current_statement = ""
        
        for line in schema_sql.split('\n'):
            # Skip comments and empty lines
            stripped = line.strip()
            if not stripped or stripped.startswith('--') or stripped.startswith('/*'):
                continue
            
            current_statement += line + '\n'
            
            # If line ends with semicolon, it's a complete statement
            if stripped.endswith(';'):
                statements.append(current_statement.strip())
                current_statement = ""
        
        # Execute each statement
        executed = 0
        for stmt in statements:
            if stmt:
                try:
                    cursor.execute(stmt)
                    executed += 1
                except Exception as e:
                    # Some errors are expected (like table already exists)
                    if "already exists" not in str(e).lower():
                        print(f"⚠️  Warning: {e}")
        
        conn.commit()
        print(f"✅ Executed {executed} statements")
        
        # Verify tables created
        cursor.execute("SHOW TABLES LIKE 'dim_%'")
        dim_tables = [row[0] for row in cursor.fetchall()]
        
        cursor.execute("SHOW TABLES LIKE 'fact_%'")
        fact_tables = [row[0] for row in cursor.fetchall()]
        
        print(f"\n📊 Created tables:")
        print(f"   Dimension tables: {len(dim_tables)}")
        for table in dim_tables:
            print(f"     - {table}")
        
        print(f"   Fact tables: {len(fact_tables)}")
        for table in fact_tables:
            print(f"     - {table}")
        
        print("\n✅ Schema creation completed!")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    finally:
        if conn:
            conn.close()
            print("🔌 Connection closed")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())

