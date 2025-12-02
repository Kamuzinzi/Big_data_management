"""
ETL Script: Load Survey Questions from Excel to MySQL
Improved version that handles merged cells properly
"""

import pandas as pd
import pymysql
from sqlalchemy import create_engine
import json
import sys
import os
import re

# Add parent directory to path for config
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

try:
    from config import RDS_ENDPOINT, RDS_USER, RDS_PASSWORD, RDS_DATABASE
except ImportError:
    print("ERROR: config.py not found. Please create config.py with database credentials.")
    sys.exit(1)

def parse_cc_questions(excel_file):
    """Parse CC Survey Questions sheet"""
    df = pd.read_excel(excel_file, sheet_name='CC_Survey Questions', header=None)
    
    questions = []
    current_question = None
    
    for idx, row in df.iterrows():
        col0 = row[0]  # Question No column
        col1 = row[1]  # Question column
        col2 = row[2]  # Answer Code column
        
        # Check if this is a new question row
        if pd.notna(col0):
            val = str(col0).strip()
            # Check if it's a number (question number)
            if val.isdigit():
                # Save previous question if exists
                if current_question is not None:
                    questions.append(current_question)
                
                # Start new question
                current_question = {
                    'question_no': int(val),
                    'question_text': str(col1).strip() if pd.notna(col1) else None,
                    'survey_type': 'CC',
                    'answer_options': []
                }
                
                # Add answer code from same row if exists
                if pd.notna(col2):
                    current_question['answer_options'].append(str(col2).strip())
        
        # If we're in a question block, collect answer options
        elif current_question is not None:
            if pd.notna(col2):
                answer = str(col2).strip()
                # Skip if it's a header row
                if answer.lower() not in ['answer code', 'question', 'question no']:
                    current_question['answer_options'].append(answer)
    
    # Don't forget the last question
    if current_question is not None:
        questions.append(current_question)
    
    return questions

def parse_fs_questions(excel_file):
    """Parse FS Survey Questions sheet"""
    df = pd.read_excel(excel_file, sheet_name='FS_Survey Questions', header=None)
    
    questions = []
    current_question = None
    
    for idx, row in df.iterrows():
        col0 = row[0]  # Question No column
        col1 = row[1]  # Question column
        col2 = row[2]  # Answer Code column
        
        # Check if this is a new question row
        if pd.notna(col0):
            val = str(col0).strip()
            # Check if it's a number (question number)
            if val.isdigit():
                # Save previous question if exists
                if current_question is not None:
                    questions.append(current_question)
                
                # Start new question
                current_question = {
                    'question_no': int(val),
                    'question_text': str(col1).strip() if pd.notna(col1) else None,
                    'survey_type': 'FS',
                    'answer_options': []
                }
                
                # Add answer code from same row if exists
                if pd.notna(col2):
                    answer = str(col2).strip()
                    if answer.lower() not in ['answer code', 'question', 'question no']:
                        current_question['answer_options'].append(answer)
        
        # If we're in a question block, collect answer options
        elif current_question is not None:
            if pd.notna(col2):
                answer = str(col2).strip()
                # Skip if it's a header row
                if answer.lower() not in ['answer code', 'question', 'question no']:
                    current_question['answer_options'].append(answer)
    
    # Don't forget the last question
    if current_question is not None:
        questions.append(current_question)
    
    return questions

def determine_answer_type(question_text, answer_options):
    """Determine answer type based on question and options"""
    if not answer_options:
        return 'text'
    
    # Check for numeric scale (0-10)
    numeric_answers = [opt for opt in answer_options if re.match(r'^\d+', opt.strip())]
    if len(numeric_answers) >= 5:  # Likely a scale
        return 'numeric_scale'
    
    # Check for yes/no
    if len(answer_options) == 2:
        answers_lower = [opt.lower() for opt in answer_options]
        if any('yes' in a or 'no' in a for a in answers_lower):
            return 'yes_no'
    
    # Check for satisfaction scale
    if any('satisfied' in opt.lower() or 'dissatisfied' in opt.lower() for opt in answer_options):
        return 'satisfaction_scale'
    
    # Multiple choice
    if len(answer_options) > 2:
        return 'multiple_choice'
    
    return 'text'

def main():
    """Main ETL function"""
    print("=" * 80)
    print("ETL: Loading Survey Questions from Excel")
    print("=" * 80)
    
    excel_file = 'NPS Survey_Questions_CC_FS.xlsx'
    if not os.path.exists(excel_file):
        print(f"ERROR: {excel_file} not found. Please ensure file is in project root.")
        return
    
    # Parse questions
    print(f"\nParsing {excel_file}...")
    print("  Reading CC questions...")
    cc_questions = parse_cc_questions(excel_file)
    print(f"  Found {len(cc_questions)} CC questions")
    
    print("  Reading FS questions...")
    fs_questions = parse_fs_questions(excel_file)
    print(f"  Found {len(fs_questions)} FS questions")
    
    all_questions = cc_questions + fs_questions
    print(f"\nTotal questions: {len(all_questions)}")
    
    # Show sample
    print("\nSample questions:")
    for q in all_questions[:3]:
        print(f"  Q{q['question_no']} ({q['survey_type']}): {q['question_text'][:60]}...")
        print(f"    Answer options: {len(q['answer_options'])} options")
        if q['answer_options']:
            print(f"    First few: {q['answer_options'][:3]}")
    
    # Create connection (URL encode password for special characters)
    from urllib.parse import quote_plus
    encoded_password = quote_plus(RDS_PASSWORD)
    connection_string = f'mysql+pymysql://{RDS_USER}:{encoded_password}@{RDS_ENDPOINT}/{RDS_DATABASE}'
    engine = create_engine(connection_string, echo=False)
    
    # Prepare data for insertion
    print("\nPreparing data for insertion...")
    questions_data = []
    for q in all_questions:
        if q['question_text']:  # Only add if question text exists
            answer_type = determine_answer_type(q['question_text'], q['answer_options'])
            questions_data.append({
                'question_no': q['question_no'],
                'question_text': q['question_text'],
                'survey_type': q['survey_type'],
                'answer_type': answer_type,
                'answer_options': json.dumps(q['answer_options']) if q['answer_options'] else None
            })
    
    # Create DataFrame
    df = pd.DataFrame(questions_data)
    print(f"\nQuestions to insert: {len(df)}")
    
    # Load to database
    print("\nLoading to database...")
    try:
        df.to_sql('survey_questions', engine, if_exists='append', index=False, method='multi')
        print(f"✓ Loaded {len(df)} survey questions")
        
        # Verify
        with engine.connect() as conn:
            result = pd.read_sql("SELECT COUNT(*) as cnt FROM survey_questions", conn)
            print(f"✓ Total questions in database: {result['cnt'].iloc[0]}")
            
            # Show breakdown
            result = pd.read_sql("""
                SELECT survey_type, COUNT(*) as count 
                FROM survey_questions 
                GROUP BY survey_type
            """, conn)
            print("\nBreakdown by survey type:")
            print(result.to_string(index=False))
            
            # Show sample questions
            print("\nSample questions in database:")
            result = pd.read_sql("""
                SELECT question_no, survey_type, 
                       LEFT(question_text, 60) as question_preview
                FROM survey_questions 
                ORDER BY survey_type, question_no
                LIMIT 10
            """, conn)
            print(result.to_string(index=False))
        
    except Exception as e:
        print(f"\nERROR during load: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("ETL Complete!")
    print("=" * 80)
    print("\nNext step: Load survey_responses from CSV files using load_cc_nps.py")

if __name__ == "__main__":
    main()

