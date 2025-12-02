"""
Run MySQL Schema Creation Script
This will create all tables in your RDS database
"""

import pymysql
import sys
import os

# Try to import config, otherwise ask for details
try:
    from config import RDS_ENDPOINT, RDS_USER, RDS_PASSWORD, RDS_DATABASE
    print("Using config.py for connection details")
except ImportError:
    print("config.py not found. Please provide connection details:")
    RDS_ENDPOINT = input("RDS Endpoint: ").strip()
    RDS_USER = input("Username (default: admin): ").strip() or "admin"
    RDS_PASSWORD = input("Password: ").strip()
    RDS_DATABASE = input("Database name (default: lg_customer_service): ").strip() or "lg_customer_service"

print("=" * 80)
print("Creating MySQL Schema")
print("=" * 80)
print(f"Endpoint: {RDS_ENDPOINT}")
print(f"Database: {RDS_DATABASE}")

# Read schema file (use complete schema with all columns)
schema_file = 'schemas/mysql_schema_complete.sql'
if not os.path.exists(schema_file):
    # Fallback to improved schema
    schema_file = 'schemas/mysql_schema_improved.sql'
    if not os.path.exists(schema_file):
        # Fallback to original schema
        schema_file = 'schemas/mysql_schema.sql'
        if not os.path.exists(schema_file):
            print(f"ERROR: Schema file not found!")
            sys.exit(1)
        print(f"Using: {schema_file}")
    else:
        print(f"Using improved schema: {schema_file}")
else:
    print(f"Using complete schema (all columns included): {schema_file}")

print(f"\nReading schema from: {schema_file}")

try:
    # Connect to database
    print("\n1. Connecting to MySQL...")
    conn = pymysql.connect(
        host=RDS_ENDPOINT,
        user=RDS_USER,
        password=RDS_PASSWORD,
        database=RDS_DATABASE,
        charset='utf8mb4',
        cursorclass=pymysql.cursors.DictCursor
    )
    print("   ✓ Connected!")
    
    cursor = conn.cursor()
    
    # Read and execute schema
    print("\n2. Reading schema file...")
    with open(schema_file, 'r', encoding='utf-8') as f:
        schema_sql = f.read()
    
    # Split by semicolons and execute each statement
    print("\n3. Executing schema statements...")
    statements = [s.strip() for s in schema_sql.split(';') if s.strip() and not s.strip().startswith('--')]
    
    executed = 0
    for i, statement in enumerate(statements, 1):
        if statement:
            try:
                cursor.execute(statement)
                executed += 1
                if 'CREATE TABLE' in statement.upper():
                    # Extract table name
                    table_name = statement.split('(')[0].split()[-1]
                    print(f"   ✓ Created table: {table_name}")
            except pymysql.Error as e:
                # Ignore "table already exists" errors
                if "already exists" in str(e).lower():
                    print(f"   ⚠ Table already exists (skipping)")
                else:
                    print(f"   ✗ Error: {e}")
                    print(f"   Statement: {statement[:100]}...")
    
    conn.commit()
    print(f"\n   ✓ Executed {executed} statements")
    
    # Verify tables created
    print("\n4. Verifying tables...")
    cursor.execute("SHOW TABLES")
    tables = [list(t.values())[0] for t in cursor.fetchall()]
    
    if tables:
        print(f"   ✓ Found {len(tables)} tables:")
        for table in sorted(tables):
            # Get row count
            cursor.execute(f"SELECT COUNT(*) as cnt FROM {table}")
            count = cursor.fetchone()['cnt']
            print(f"      - {table} ({count} rows)")
    else:
        print("   ⚠ No tables found")
    
    print("\n" + "=" * 80)
    print("✓ Schema creation complete!")
    print("=" * 80)
    
    cursor.close()
    conn.close()
    
except pymysql.Error as e:
    print(f"\n✗ MySQL Error: {e}")
    print("\nTroubleshooting:")
    print("1. Check your RDS endpoint is correct")
    print("2. Verify database exists (run test_connection.py first)")
    print("3. Check security group allows your IP")
    sys.exit(1)

except Exception as e:
    print(f"\n✗ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

