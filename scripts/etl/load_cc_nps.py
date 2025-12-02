"""
ETL Script: Load Call Center NPS Data to MySQL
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
    # Use pymysql connection directly, then create engine from it
    # This avoids URL encoding issues with special characters in password
    import pymysql
    from sqlalchemy import create_engine
    
    # Create pymysql connection (works with password as-is)
    pymysql_conn = pymysql.connect(
        host=RDS_ENDPOINT,
        user=RDS_USER,
        password=RDS_PASSWORD,
        database=RDS_DATABASE,
        charset='utf8mb4'
    )
    pymysql_conn.close()  # Just test, we'll use SQLAlchemy
    
    # For SQLAlchemy, encode special characters manually
    # %20 stays as %20, but encode # as %23 and % as %25
    safe_password = RDS_PASSWORD.replace('%', '%25').replace('#', '%23')
    connection_string = f'mysql+pymysql://{RDS_USER}:{safe_password}@{RDS_ENDPOINT}/{RDS_DATABASE}'
    engine = create_engine(connection_string, echo=False)
    return engine

def load_call_codes(df, engine):
    """Load unique call codes to lookup table"""
    print("Loading call codes...")
    call_codes = df[['_Call_Code', '_Call_Code_Description__1st_Level_', '_Call_Code_Description__2nd_Level_']].drop_duplicates()
    call_codes = call_codes[call_codes['_Call_Code'].notna()]
    call_codes.columns = ['call_code', 'description_level1', 'description_level2']
    
    # Remove duplicates within the data itself (in case same code appears with different descriptions)
    call_codes = call_codes.drop_duplicates(subset=['call_code'], keep='first')
    
    # Check existing call codes and only insert new ones
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT call_code FROM call_codes", conn)
        if not existing.empty:
            initial_count = len(call_codes)
            call_codes = call_codes[~call_codes['call_code'].isin(existing['call_code'])]
            print(f"  {len(call_codes)} new call codes to insert (skipping {initial_count - len(call_codes)} existing)")
    
    if len(call_codes) > 0:
        call_codes.to_sql('call_codes', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(call_codes)} call codes")
    else:
        print("All call codes already exist, skipping")

def load_customers(df, engine):
    """Load unique customers"""
    print("Loading customers...")
    customers = df[['_End_User_Code', 'Contact_Point2', 'Contact_Point']].drop_duplicates(subset=['_End_User_Code'])
    customers = customers[customers['_End_User_Code'].notna()]
    
    # Map to schema
    customers_df = pd.DataFrame({
        'customer_id': customers['_End_User_Code'],
        'end_user_code': customers['_End_User_Code'],
        'contact_point': customers['Contact_Point2'].fillna(customers['Contact_Point']),
        'state': None,  # Not in CC data
        'zip_code': None
    })
    
    # Check existing customers
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT customer_id FROM customers", conn)
        if not existing.empty:
            customers_df = customers_df[~customers_df['customer_id'].isin(existing['customer_id'])]
            print(f"  {len(customers_df)} new customers to insert")
    
    if len(customers_df) > 0:
        customers_df.to_sql('customers', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(customers_df)} customers")
    else:
        print("All customers already exist, skipping")

def load_products(df, engine):
    """Load unique products"""
    print("Loading products...")
    products = df[['_Model', '_Serial_No', '_Service_Product_Group_Name', '_Service_Product_Name', '_Product', '_Purchase_Date', 'Warranty']].drop_duplicates(subset=['_Serial_No'])
    products = products[products['_Serial_No'].notna()]
    
    # Convert purchase date
    products['_Purchase_Date'] = pd.to_datetime(products['_Purchase_Date'], errors='coerce')
    
    products_df = pd.DataFrame({
        'model_code': products['_Model'].replace('<NULL>', None),
        'serial_no': products['_Serial_No'],
        'product_group': products['_Service_Product_Group_Name'],
        'service_product_name': products['_Service_Product_Name'],
        'product_category': products['_Product'],
        'purchase_date': products['_Purchase_Date'],
        'warranty_status': products['Warranty']
    })
    
    # Check existing products
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT serial_no FROM products WHERE serial_no IS NOT NULL", conn)
        if not existing.empty:
            products_df = products_df[~products_df['serial_no'].isin(existing['serial_no'])]
            print(f"  {len(products_df)} new products to insert")
    
    if len(products_df) > 0:
        products_df.to_sql('products', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(products_df)} products")
    else:
        print("All products already exist, skipping")

def load_agents(df, engine):
    """Load unique agents"""
    print("Loading agents...")
    agents = df[['_Receipt_User_ID', '_Receipt_User_Name', 'Vendor', '_Receipt_Department', 'Supervisor', 'Manager', 'SOM']].drop_duplicates(subset=['_Receipt_User_ID'])
    agents = agents[agents['_Receipt_User_ID'].notna()]
    
    agents_df = pd.DataFrame({
        'agent_user_id': agents['_Receipt_User_ID'],
        'agent_name': agents['_Receipt_User_Name'],
        'vendor': agents['Vendor'],
        'department': agents['_Receipt_Department'],
        'supervisor': agents['Supervisor'],
        'manager': agents['Manager'],
        'som': agents['SOM']
    })
    
    # Check existing agents
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT agent_user_id FROM agents", conn)
        if not existing.empty:
            agents_df = agents_df[~agents_df['agent_user_id'].isin(existing['agent_user_id'])]
            print(f"  {len(agents_df)} new agents to insert")
    
    if len(agents_df) > 0:
        agents_df.to_sql('agents', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(agents_df)} agents")
    else:
        print("All agents already exist, skipping")

def load_interactions(df, engine):
    """Load service interactions"""
    print("Loading service interactions...")
    
    # Get foreign key mappings
    with engine.connect() as conn:
        customers_map = pd.read_sql("SELECT customer_id, end_user_code FROM customers", conn)
        products_map = pd.read_sql("SELECT product_id, serial_no FROM products", conn)
        agents_map = pd.read_sql("SELECT agent_id, agent_user_id FROM agents", conn)
    
    # Merge to get foreign keys
    df_merged = df.merge(customers_map, left_on='_End_User_Code', right_on='end_user_code', how='left')
    df_merged = df_merged.merge(products_map, left_on='_Serial_No', right_on='serial_no', how='left')
    df_merged = df_merged.merge(agents_map, left_on='_Receipt_User_ID', right_on='agent_user_id', how='left')
    
    # Convert dates
    df_merged['Day_YYYYMMDD'] = pd.to_datetime(df_merged['Day_YYYYMMDD'], format='%Y%m%d', errors='coerce')
    df_merged['Completion_YYYYMMDD'] = pd.to_datetime(df_merged['Completion_YYYYMMDD'], format='%Y%m%d', errors='coerce')
    
    # Extract quarter from date (Q1, Q2, Q3, Q4)
    def get_quarter(date):
        if pd.isna(date):
            return None
        try:
            quarter = (date.month - 1) // 3 + 1
            year = date.year
            return f"{year}Q{quarter}"
        except:
            return None
    
    df_merged['quarter'] = df_merged['Day_YYYYMMDD'].apply(get_quarter)
    # Also try to get from Quarter column if it exists
    if 'Quarter' in df_merged.columns:
        df_merged['quarter'] = df_merged['Quarter'].fillna(df_merged['quarter'])
    
    interactions_df = pd.DataFrame({
        'interaction_id': df_merged['Servey_Target_No_'],
        'customer_id': df_merged['customer_id'],
        'product_id': df_merged['product_id'],
        'agent_id': df_merged['agent_id'],
        'interaction_date': df_merged['Day_YYYYMMDD'],
        'completion_date': df_merged['Completion_YYYYMMDD'],
        'quarter': df_merged['quarter'],
        'call_code': df_merged['_Call_Code'],
        'symptom': df_merged['_Symptom'],
        'symptom_sub': df_merged['_Symptom_Sub'],
        'warranty_status': df_merged['Warranty'],
        'gsfs_id': df_merged['GSFS_ID'],
        # Non-derivable columns for Tableau analysis
        'media_type': df_merged.get('_Receipt_Media_Typs', None),
        'company_code': df_merged.get('Company_Code', None),
        'cic_group_name': df_merged.get('_CIC_Group_Name', None),
        'end_user_type': df_merged.get('_End_User_Type', None),
        'completion_type': df_merged.get('Completion_Type', None),
        'cnn_completion_flag': df_merged.get('_CNN_Completion_Flag', None)
    })
    
    # Remove duplicates (one row per interaction)
    interactions_df = interactions_df.drop_duplicates(subset=['interaction_id'])
    
    # Check existing interactions
    with engine.connect() as conn:
        existing = pd.read_sql("SELECT interaction_id FROM service_interactions", conn)
        if not existing.empty:
            interactions_df = interactions_df[~interactions_df['interaction_id'].isin(existing['interaction_id'])]
            print(f"  {len(interactions_df)} new interactions to insert")
    
    if len(interactions_df) > 0:
        interactions_df.to_sql('service_interactions', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(interactions_df)} interactions")
    else:
        print("All interactions already exist, skipping")

def load_survey_responses(df, engine):
    """Load survey responses"""
    print("Loading survey responses...")
    
    # Get question_id mapping from survey_questions
    with engine.connect() as conn:
        questions_map = pd.read_sql("SELECT question_id, question_no, survey_type FROM survey_questions WHERE survey_type='CC'", conn)
    
    # Merge to get question_id
    df_merged = df.merge(questions_map, left_on='Question_No', right_on='question_no', how='left')
    
    # Check for missing question_ids (should not happen, but handle gracefully)
    missing_questions = df_merged[df_merged['question_id'].isna()]
    if len(missing_questions) > 0:
        print(f"  ⚠️  Warning: {len(missing_questions)} responses have no matching question_id")
        print(f"     Question numbers: {missing_questions['Question_No'].unique()}")
        # Remove rows without question_id (can't insert due to NOT NULL constraint)
        df_merged = df_merged[df_merged['question_id'].notna()]
        print(f"     Removing {len(missing_questions)} rows without valid question_id")
    
    # Extract quarter from survey date
    survey_dates = pd.to_datetime(df_merged['Completion_YYYYMMDD'], format='%Y%m%d', errors='coerce')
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
    # Also try to get from Quarter column if it exists
    if 'Quarter' in df_merged.columns:
        quarters = df_merged['Quarter'].fillna(quarters)
    
    surveys_df = pd.DataFrame({
        'interaction_id': df_merged['Servey_Target_No_'],
        'repair_id': None,
        'question_id': df_merged['question_id'],
        'question_no': df_merged['Question_No'],
        'answer_code': df_merged['Answer_Code'],
        'answer_desc': df_merged['Answer_Desc'],
        'nps_score': df_merged['_NPS_Answer_Code__'],
        'nps_category': df_merged['_NPS_Category__1__'],
        'csr_value': df_merged['_CSR_Value_'],
        'survey_date': survey_dates,
        'quarter': quarters
    })
    
    # Ensure question_id is not NULL (required field)
    surveys_df = surveys_df[surveys_df['question_id'].notna()]
    
    # Check existing responses (based on interaction_id + question_no)
    with engine.connect() as conn:
        existing = pd.read_sql("""
            SELECT interaction_id, question_no 
            FROM survey_responses 
            WHERE interaction_id IS NOT NULL
        """, conn)
        if not existing.empty:
            existing['key'] = existing['interaction_id'] + '_' + existing['question_no'].astype(str)
            surveys_df['key'] = surveys_df['interaction_id'] + '_' + surveys_df['question_no'].astype(str)
            surveys_df = surveys_df[~surveys_df['key'].isin(existing['key'])]
            surveys_df = surveys_df.drop(columns=['key'])
            print(f"  {len(surveys_df)} new survey responses to insert")
    
    if len(surveys_df) > 0:
        surveys_df.to_sql('survey_responses', engine, if_exists='append', index=False, method='multi')
        print(f"Loaded {len(surveys_df)} survey responses")
    else:
        print("All survey responses already exist, skipping")

def main():
    """Main ETL function"""
    print("=" * 80)
    print("ETL: Loading Call Center NPS Data")
    print("=" * 80)
    
    # Get project root directory (2 levels up from this script: scripts/etl/ -> scripts/ -> project/)
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.dirname(os.path.dirname(script_dir))
    
    # File paths (relative to project root)
    file1 = os.path.join(project_root, 'CC NPS raw_202510_1.csv')
    file2 = os.path.join(project_root, 'CC NPS raw_202510_2.csv')
    
    print(f"Project root: {project_root}")
    print(f"Looking for file1: {file1}")
    print(f"Looking for file2: {file2}")
    
    if not os.path.exists(file1):
        print(f"ERROR: {file1} not found.")
        print(f"Current working directory: {os.getcwd()}")
        print(f"Please ensure file is in project root: {project_root}")
        return
    
    # Create connection
    engine = create_connection()
    
    # Load data
    print(f"\nLoading {file1}...")
    df1 = pd.read_csv(file1, low_memory=False)
    print(f"Loaded {len(df1)} rows")
    
    if os.path.exists(file2):
        print(f"\nLoading {file2}...")
        df2 = pd.read_csv(file2, low_memory=False)
        print(f"Loaded {len(df2)} rows")
        df = pd.concat([df1, df2], ignore_index=True)
    else:
        df = df1
    
    print(f"\nTotal rows to process: {len(df)}")
    
    # Remove duplicates (same survey + same question)
    print(f"\nRemoving duplicates...")
    initial_count = len(df)
    df = df.drop_duplicates(subset=['Servey_Target_No_', 'Question_No'], keep='first')
    duplicates_removed = initial_count - len(df)
    if duplicates_removed > 0:
        print(f"  Removed {duplicates_removed:,} duplicate rows")
    print(f"  Processing {len(df):,} unique rows")
    
    # Load in order (respecting foreign keys)
    try:
        load_call_codes(df, engine)
        load_customers(df, engine)
        load_products(df, engine)
        load_agents(df, engine)
        load_interactions(df, engine)
        load_survey_responses(df, engine)
        
        print("\n" + "=" * 80)
        print("ETL Complete!")
        print("=" * 80)
        
    except Exception as e:
        print(f"\nERROR during ETL: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()

