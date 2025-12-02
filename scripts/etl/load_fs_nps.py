"""
ETL Script: Load Field Service NPS Data to MySQL
Author: Team
Date: 2025

This script:
1. Loads FS NPS survey responses into survey_responses table
2. Updates customers table with State and zip_code
3. Populates FS-specific columns in survey_responses
4. Updates repairs table with FS-specific columns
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
    safe_password = RDS_PASSWORD.replace('%', '%25').replace('#', '%23')
    connection_string = f'mysql+pymysql://{RDS_USER}:{safe_password}@{RDS_ENDPOINT}/{RDS_DATABASE}'
    engine = create_engine(connection_string, echo=False)
    return engine

def update_customers_with_location(df, engine):
    """Update customers table with State and zip_code from FS NPS data"""
    print("Updating customers with State and zip_code...")
    
    # Get state/zip data from FS NPS (one per survey, not per question)
    survey_data = df[df['GSFS_Receipt_No_'].notna()].groupby('RNN').first().reset_index()
    location_data = survey_data[['GSFS_Receipt_No_', 'State', 'zip_code']].dropna(subset=['State', 'zip_code'], how='all')
    
    if len(location_data) == 0:
        print("  No State/zip_code data found in FS NPS")
        return
    
    print(f"  Found {len(location_data)} repairs with State/zip_code data")
    
    # Link to customers via: repairs -> products -> service_interactions -> customers
    conn = pymysql.connect(
        host=RDS_ENDPOINT,
        user=RDS_USER,
        password=RDS_PASSWORD,
        database=RDS_DATABASE
    )
    cursor = conn.cursor()
    
    # Create a mapping of repair_id -> (state, zip_code)
    repair_location_map = {}
    for _, row in location_data.iterrows():
        repair_id = row['GSFS_Receipt_No_']
        state = row['State'] if pd.notna(row['State']) else None
        zip_code = str(int(row['zip_code'])) if pd.notna(row['zip_code']) else None
        if state or zip_code:
            repair_location_map[repair_id] = (state, zip_code)
    
    print(f"  Created mapping for {len(repair_location_map)} repairs")
    
    # Update customers via: repairs -> products -> service_interactions -> customers
    # SQL query to link and update
    update_sql = """
        UPDATE customers c
        INNER JOIN service_interactions si ON c.customer_id = si.customer_id
        INNER JOIN products p ON si.product_id = p.product_id
        INNER JOIN repairs r ON r.product_id = p.product_id
        SET 
            c.state = %s,
            c.zip_code = %s
        WHERE r.repair_id = %s
        AND (c.state IS NULL OR c.zip_code IS NULL)
    """
    
    updated = 0
    for repair_id, (state, zip_code) in repair_location_map.items():
        cursor.execute(update_sql, (state, zip_code, repair_id))
        if cursor.rowcount > 0:
            updated += cursor.rowcount
        if updated % 100 == 0 and updated > 0:
            print(f"  Updated {updated} customers...")
            conn.commit()
    
    conn.commit()
    
    # Also try direct update for repairs that might link differently
    # Some repairs might link to customers through other paths
    print(f"  ✓ Updated {updated} customers with State/zip_code via repairs->products->interactions")
    
    # Check final count
    cursor.execute("SELECT COUNT(*) FROM customers WHERE state IS NOT NULL OR zip_code IS NOT NULL")
    final_count = cursor.fetchone()[0]
    print(f"  Total customers with State/zip_code: {final_count}")
    
    cursor.close()
    conn.close()

def load_survey_responses(df, engine):
    """Load FS NPS survey responses"""
    print("Loading FS NPS survey responses...")
    
    # Get question_id mapping from survey_questions (FS type)
    with engine.connect() as conn:
        questions_map = pd.read_sql("SELECT question_id, question_no, survey_type FROM survey_questions WHERE survey_type='FS'", conn)
    
    if questions_map.empty:
        print("  ⚠️  Warning: No FS survey questions found. Make sure survey_questions are loaded.")
        return
    
    # Map question number (FS uses 'No' column)
    df_merged = df.merge(questions_map, left_on='No', right_on='question_no', how='left')
    
    # Check for missing question_ids
    missing_questions = df_merged[df_merged['question_id'].isna()]
    if len(missing_questions) > 0:
        print(f"  ⚠️  Warning: {len(missing_questions)} responses have no matching question_id")
        print(f"     Question numbers: {sorted(missing_questions['No'].dropna().unique())}")
        df_merged = df_merged[df_merged['question_id'].notna()]
        print(f"     Processing {len(df_merged)} responses with valid question_id")
    
    # Convert survey date
    survey_dates = pd.to_datetime(df_merged['Repair_End_Date_YYYYMMDD'], format='%Y%m%d', errors='coerce')
    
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
    quarters = survey_dates.apply(get_quarter)
    
    # Also try to get from Quarter column if it exists (format might be different)
    if 'Quarter' in df_merged.columns:
        # FS NPS Quarter might be in format like "2025Q4" or "25.4Q" - normalize it
        quarter_col = df_merged['Quarter'].copy()
        # Convert "25.4Q" format to "2025Q4"
        def normalize_quarter(q):
            if pd.isna(q):
                return None
            q_str = str(q)
            if '.' in q_str and 'Q' in q_str:
                # Format like "25.4Q" -> "2025Q4"
                parts = q_str.replace('Q', '').split('.')
                if len(parts) == 2:
                    year = int(parts[0])
                    if year < 100:
                        year = 2000 + year
                    quarter_num = int(parts[1])
                    return f"{year}Q{quarter_num}"
            return q_str if 'Q' in q_str else None
        quarter_col_normalized = quarter_col.apply(normalize_quarter)
        quarters = quarter_col_normalized.fillna(quarters)
    
    # Extract NPS score from answer_code (if it's a numeric question)
    # FS NPS question 1 is typically the NPS question (0-10 scale)
    nps_scores = None
    if 'Answer_Code' in df_merged.columns:
        # Try to extract numeric NPS scores
        nps_scores = pd.to_numeric(df_merged['Answer_Code'], errors='coerce')
        # Only use if it's between 0-10
        nps_scores = nps_scores[(nps_scores >= 0) & (nps_scores <= 10)]
    
    # Create survey responses dataframe
    surveys_df = pd.DataFrame({
        'interaction_id': None,  # FS surveys don't have interaction_id
        'repair_id': df_merged['GSFS_Receipt_No_'],  # Link to repairs
        'question_id': df_merged['question_id'],
        'question_no': df_merged['No'],
        'answer_code': df_merged.get('Answer_Code', None),
        'answer_desc': df_merged.get('Answer_Desc', None),
        'nps_score': nps_scores if nps_scores is not None else None,
        'nps_category': None,  # FS NPS may not have this pre-calculated
        'csr_value': None,  # FS NPS may not have this
        'survey_date': survey_dates,
        'quarter': quarters,
        # FS-specific columns
        'channel': df_merged.get('Channel', None),
        'channel_code': df_merged.get('Channel_Code', None),
        'division_name': df_merged.get('Division_Name', None),
        'company_code': df_merged.get('Company_Code', None),
        'rtat_3d_city': df_merged.get('RTAT_3D_City', None),
        'warranty_type': df_merged.get('Warranty_Type', None),
        'svc_engineer_code': df_merged.get('SVC_Engineer_Code', None),
        'kpi_category1': df_merged.get('KPI_Category1', None),
        'rsm': df_merged.get('RSM', None),
        'asm': df_merged.get('ASM', None),
    })
    
    # Remove rows without required fields
    surveys_df = surveys_df[surveys_df['question_id'].notna()]
    surveys_df = surveys_df[surveys_df['repair_id'].notna()]
    
    # Verify repair_ids exist in repairs table (foreign key constraint)
    with engine.connect() as conn:
        valid_repairs = pd.read_sql("SELECT repair_id FROM repairs", conn)
        if not valid_repairs.empty:
            initial_count = len(surveys_df)
            surveys_df = surveys_df[surveys_df['repair_id'].isin(valid_repairs['repair_id'])]
            removed = initial_count - len(surveys_df)
            if removed > 0:
                print(f"  ⚠️  Removed {removed} responses with invalid repair_id (repair doesn't exist)")
    
    # Check existing responses (based on repair_id + question_no)
    with engine.connect() as conn:
        existing = pd.read_sql("""
            SELECT repair_id, question_no 
            FROM survey_responses 
            WHERE repair_id IS NOT NULL
        """, conn)
        if not existing.empty:
            existing['key'] = existing['repair_id'] + '_' + existing['question_no'].astype(str)
            surveys_df['key'] = surveys_df['repair_id'].astype(str) + '_' + surveys_df['question_no'].astype(str)
            initial_count = len(surveys_df)
            surveys_df = surveys_df[~surveys_df['key'].isin(existing['key'])]
            surveys_df = surveys_df.drop(columns=['key'])
            print(f"  {len(surveys_df)} new survey responses to insert (skipping {initial_count - len(surveys_df)} existing)")
    
    if len(surveys_df) > 0:
        # Batch insert to avoid SQL statement size limits
        batch_size = 5000
        total_batches = (len(surveys_df) + batch_size - 1) // batch_size
        
        for i in range(0, len(surveys_df), batch_size):
            batch = surveys_df.iloc[i:i+batch_size]
            batch_num = (i // batch_size) + 1
            batch.to_sql('survey_responses', engine, if_exists='append', index=False, method='multi')
            print(f"  Loaded batch {batch_num}/{total_batches} ({len(batch)} responses)")
        
        print(f"✓ Loaded {len(surveys_df)} FS survey responses total")
    else:
        print("All FS survey responses already exist, skipping")

def update_repairs_with_fs_data(df, engine):
    """Update repairs table with FS-specific columns from FS NPS data"""
    print("Updating repairs with FS-specific columns...")
    
    # Get unique repair data from FS NPS (one row per repair)
    repair_data = df[df['GSFS_Receipt_No_'].notna()].groupby('GSFS_Receipt_No_').first().reset_index()
    
    # Prepare update data
    updates = repair_data[[
        'GSFS_Receipt_No_',
        'Channel', 'Channel_Code', 'Division_Name', 'Division_Code', 'Company_Code',
        'RTAT_3D_City', 'Warranty_Type', 'SVC_Engineer_Code', 'KPI_Category1',
        'RSM', 'ASM'
    ]].dropna(subset=['GSFS_Receipt_No_'])
    
    if len(updates) == 0:
        print("  No repair data to update")
        return
    
    # Update repairs table
    conn = pymysql.connect(
        host=RDS_ENDPOINT,
        user=RDS_USER,
        password=RDS_PASSWORD,
        database=RDS_DATABASE
    )
    cursor = conn.cursor()
    
    updated = 0
    for _, row in updates.iterrows():
        update_sql = """
            UPDATE repairs 
            SET 
                channel = %s,
                channel_code = %s,
                division_name = %s,
                division_code = %s,
                company_code = %s,
                rtat_3d_city = %s,
                warranty_type = %s,
                svc_engineer_code = %s,
                kpi_category1 = %s,
                rsm = %s,
                asm = %s
            WHERE repair_id = %s
            AND (channel IS NULL OR channel = '')
        """
        cursor.execute(update_sql, (
            row.get('Channel') if pd.notna(row.get('Channel')) else None,
            row.get('Channel_Code') if pd.notna(row.get('Channel_Code')) else None,
            row.get('Division_Name') if pd.notna(row.get('Division_Name')) else None,
            row.get('Division_Code') if pd.notna(row.get('Division_Code')) else None,
            row.get('Company_Code') if pd.notna(row.get('Company_Code')) else None,
            row.get('RTAT_3D_City') if pd.notna(row.get('RTAT_3D_City')) else None,
            row.get('Warranty_Type') if pd.notna(row.get('Warranty_Type')) else None,
            row.get('SVC_Engineer_Code') if pd.notna(row.get('SVC_Engineer_Code')) else None,
            row.get('KPI_Category1') if pd.notna(row.get('KPI_Category1')) else None,
            row.get('RSM') if pd.notna(row.get('RSM')) else None,
            row.get('ASM') if pd.notna(row.get('ASM')) else None,
            row['GSFS_Receipt_No_']
        ))
        if cursor.rowcount > 0:
            updated += 1
        if updated % 1000 == 0:
            print(f"  Updated {updated} repairs...")
            conn.commit()
    
    conn.commit()
    cursor.close()
    conn.close()
    
    print(f"  ✓ Updated {updated} repairs with FS-specific columns")

def main():
    """Main ETL function"""
    print("=" * 80)
    print("ETL: Loading Field Service NPS Data")
    print("=" * 80)
    
    # Get project root directory
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    file_path = os.path.join(project_root, "FS NPS raw_202510.csv")
    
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
    
    # 1. Load survey responses
    load_survey_responses(df, engine)
    
    # 2. Update repairs with FS-specific columns
    update_repairs_with_fs_data(df, engine)
    
    # 3. Update customers with State/zip_code (note: requires proper linking)
    update_customers_with_location(df, engine)
    
    print("\n" + "=" * 80)
    print("ETL Complete!")
    print("=" * 80)
    print("\nNote: Customer State/zip_code update requires linking via repairs->products->customers")
    print("      This can be done manually or with additional linking logic.")

if __name__ == "__main__":
    main()

