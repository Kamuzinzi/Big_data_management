"""
ETL Script: Load Field Service In-Warranty Data to MySQL
Author: Team
Date: 2025
"""

import pandas as pd
import pymysql
from sqlalchemy import create_engine
import sys
import os
from datetime import datetime

# Add parent directory to path for config
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

try:
    from config import RDS_ENDPOINT, RDS_USER, RDS_PASSWORD, RDS_DATABASE
except ImportError:
    print("ERROR: config.py not found. Please create config.py with database credentials.")
    sys.exit(1)

def create_connection():
    """Create database connection"""
    # For SQLAlchemy, encode special characters manually
    safe_password = RDS_PASSWORD.replace('%', '%25').replace('#', '%23')
    connection_string = f'mysql+pymysql://{RDS_USER}:{safe_password}@{RDS_ENDPOINT}/{RDS_DATABASE}'
    engine = create_engine(connection_string, echo=False)
    return engine

def load_repair_codes(df, engine):
    """Load unique repair codes to lookup table"""
    print("Loading repair codes...")
    repair_codes = df[['Primary_Repair_Code', 'Primary_Repair_Desc']].drop_duplicates()
    repair_codes = repair_codes[repair_codes['Primary_Repair_Code'].notna()]
    repair_codes.columns = ['repair_code', 'repair_description']
    
    # Remove duplicates within the data itself
    repair_codes = repair_codes.drop_duplicates(subset=['repair_code'], keep='first')
    
    # Check existing repair codes
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT repair_code FROM repair_codes", conn)
        if not existing.empty:
            initial_count = len(repair_codes)
            repair_codes = repair_codes[~repair_codes['repair_code'].isin(existing['repair_code'])]
            print(f"  {len(repair_codes)} new repair codes to insert (skipping {initial_count - len(repair_codes)} existing)")
    
    if len(repair_codes) > 0:
        repair_codes.to_sql('repair_codes', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(repair_codes)} repair codes")
    else:
        print("All repair codes already exist, skipping")

def load_repairs(df, engine):
    """Load repair records"""
    print("Loading repairs...")
    
    # Get product_id mapping from products table
    with engine.connect() as conn:
        products_map = pd.read_sql("SELECT product_id, serial_no FROM products", conn)
    
    # Merge to get product_id
    df_merged = df.merge(products_map, left_on='Serial_No', right_on='serial_no', how='left')
    
    # Convert date
    df_merged['FO_Date'] = pd.to_datetime(df_merged['FO_Date'], format='%Y%m%d', errors='coerce')
    
    # Extract quarter from date
    def get_quarter(date):
        if pd.isna(date):
            return None
        try:
            quarter = (date.month - 1) // 3 + 1
            year = date.year
            return f"{year}Q{quarter}"
        except:
            return None
    
    df_merged['quarter'] = df_merged['FO_Date'].apply(get_quarter)
    
    repairs_df = pd.DataFrame({
        'repair_id': df_merged['GSFS_Receipt_No_'],  # Use GSFS_Receipt_No_ as repair_id
        'gsfs_receipt_no': df_merged['GSFS_Receipt_No_'],
        'product_id': df_merged['product_id'],
        'repair_date': df_merged['FO_Date'],
        'quarter': df_merged['quarter'],
        'repair_code': df_merged['Primary_Repair_Code'],
        'repair_description': df_merged['Primary_Repair_Desc'],  # Denormalize for easier queries
        'symptom': df_merged['Receipt_Detail_Symptom'],
        'service_type_code': df_merged['SVC_Type_Code']
    })
    
    # Remove duplicates (shouldn't be any, but just in case)
    repairs_df = repairs_df.drop_duplicates(subset=['repair_id'])
    
    # Check existing repairs
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT repair_id FROM repairs", conn)
        if not existing.empty:
            initial_count = len(repairs_df)
            repairs_df = repairs_df[~repairs_df['repair_id'].isin(existing['repair_id'])]
            print(f"  {len(repairs_df)} new repairs to insert (skipping {initial_count - len(repairs_df)} existing)")
    
    if len(repairs_df) > 0:
        repairs_df.to_sql('repairs', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(repairs_df)} repairs")
    else:
        print("All repairs already exist, skipping")

def main():
    """Main ETL function"""
    print("=" * 80)
    print("ETL: Loading Field Service In-Warranty Data")
    print("=" * 80)
    
    # Get project root directory
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    file_path = os.path.join(project_root, "FS IW raw_202510.csv")
    
    print(f"Project root: {project_root}")
    print(f"Looking for file: {file_path}")
    
    if not os.path.exists(file_path):
        print(f"ERROR: {file_path} not found. Please ensure file is in project root.")
        sys.exit(1)
    
    print(f"\nLoading {file_path}...")
    df = pd.read_csv(file_path, low_memory=False)
    print(f"Loaded {len(df)} rows")
    
    # Create database connection
    engine = create_connection()
    print("✓ Database connection established")
    
    # Load data
    print("\n" + "=" * 80)
    print("Loading data to database...")
    print("=" * 80)
    
    # Load repair codes first (lookup table)
    load_repair_codes(df, engine)
    
    # Load repairs
    load_repairs(df, engine)
    
    print("\n" + "=" * 80)
    print("ETL Complete!")
    print("=" * 80)
    print("\nNext step: Load FS NPS survey responses using load_fs_nps.py")

if __name__ == "__main__":
    main()

