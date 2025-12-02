#!/usr/bin/env python3
"""
Convert CSV consultation data to MongoDB Playground scripts (batched)
Splits large datasets into smaller batches for MongoDB Playground
"""

import pandas as pd
import json
import sys
import os
from datetime import datetime

def parse_consult_content(text):
    """Parse structured consultation content into sections"""
    if pd.isna(text) or not text or not isinstance(text, str):
        return None
    
    sections = {
        "raw_text": text,
        "customer_issues": None,
        "consultation_contents": None,
        "request": None,
        "ai_summary": {
            "contact_reason": None,
            "diagnosis": None,
            "solution": None,
            "executive_summary": None
        }
    }
    
    lines = text.split('\n')
    current_section = None
    current_content = []
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        if line.startswith('[') and line.endswith(']'):
            if current_section and current_content:
                content = '\n'.join(current_content).strip()
                if content:
                    if current_section == 'Customer Issues':
                        sections['customer_issues'] = content
                    elif current_section == 'Consultation contents':
                        sections['consultation_contents'] = content
                    elif current_section == 'Request':
                        sections['request'] = content
                    elif current_section == 'Contact Reason':
                        sections['ai_summary']['contact_reason'] = content
                    elif current_section == 'Diagnosis':
                        sections['ai_summary']['diagnosis'] = content
                    elif current_section == 'Solution':
                        sections['ai_summary']['solution'] = content
                    elif current_section == 'Executive Summary':
                        sections['ai_summary']['executive_summary'] = content
            
            current_section = line[1:-1]
            current_content = []
        else:
            if current_section:
                current_content.append(line)
    
    if current_section and current_content:
        content = '\n'.join(current_content).strip()
        if content:
            if current_section == 'Customer Issues':
                sections['customer_issues'] = content
            elif current_section == 'Contact Reason':
                sections['ai_summary']['contact_reason'] = content
            elif current_section == 'Diagnosis':
                sections['ai_summary']['diagnosis'] = content
            elif current_section == 'Solution':
                sections['ai_summary']['solution'] = content
            elif current_section == 'Executive Summary':
                sections['ai_summary']['executive_summary'] = content
    
    return sections

def main():
    print("=" * 80)
    print("CSV to MongoDB Playground Converter (Batched)")
    print("=" * 80)
    
    project_root = os.path.dirname(__file__)
    files = [
        os.path.join(project_root, "CC NPS raw_202510_1.csv"),
        os.path.join(project_root, "CC NPS raw_202510_2.csv")
    ]
    
    all_documents = []
    
    for file_path in files:
        if not os.path.exists(file_path):
            print(f"⚠️  Warning: {file_path} not found, skipping")
            continue
        
        print(f"\nProcessing: {os.path.basename(file_path)}...")
        df = pd.read_csv(file_path, low_memory=False)
        print(f"  Loaded {len(df)} rows")
        
        df_with_content = df[df['_Consult_Content'].notna() & (df['_Consult_Content'] != '')]
        print(f"  Found {len(df_with_content)} rows with consultation content")
        
        if len(df_with_content) == 0:
            continue
        
        for idx, row in df_with_content.iterrows():
            interaction_id = row.get('Servey_Target_No_')
            if pd.isna(interaction_id):
                continue
            
            consult_content = parse_consult_content(row.get('_Consult_Content'))
            if not consult_content:
                continue
            
            document = {
                "interaction_id": str(interaction_id),
                "consultation_content": consult_content,
                "metadata": {
                    "source_file": os.path.basename(file_path),
                    "loaded_at": datetime.now().isoformat(),
                    "content_length": len(str(consult_content.get('raw_text', '')))
                }
            }
            
            if 'End_User_Code' in row and pd.notna(row['End_User_Code']):
                document['end_user_code'] = str(row['End_User_Code'])
            if 'Model_Code' in row and pd.notna(row['Model_Code']):
                document['model_code'] = str(row['Model_Code'])
            
            all_documents.append(document)
    
    if len(all_documents) == 0:
        print("\n⚠️  No consultation summaries found")
        return
    
    print(f"\n{'=' * 80}")
    print(f"Generating batched MongoDB Playground scripts...")
    print(f"Total documents: {len(all_documents)}")
    print(f"{'=' * 80}")
    
    # Split into batches of 1000 documents
    batch_size = 1000
    num_batches = (len(all_documents) + batch_size - 1) // batch_size
    
    print(f"\nCreating {num_batches} batch files (1000 documents each)...")
    
    for batch_num in range(num_batches):
        start_idx = batch_num * batch_size
        end_idx = min(start_idx + batch_size, len(all_documents))
        batch_docs = all_documents[start_idx:end_idx]
        
        output_file = f"load_consultations_batch_{batch_num + 1}.mongodb"
        
        with open(output_file, 'w') as f:
            f.write(f"// MongoDB Playground - Batch {batch_num + 1} of {num_batches}\n")
            f.write(f"// Documents {start_idx + 1} to {end_idx}\n")
            f.write("// Right-click → 'Run MongoDB Playground'\n\n")
            f.write("use('lg_documents');\n\n")
            f.write("var documents = [\n")
            
            for i, doc in enumerate(batch_docs):
                js_doc = json.dumps(doc, indent=2, ensure_ascii=False)
                f.write(js_doc)
                if i < len(batch_docs) - 1:
                    f.write(",\n")
                else:
                    f.write("\n")
            
            f.write("];\n\n")
            f.write("var result = db.consultation_summaries.insertMany(documents);\n")
            f.write(f"print('✓ Batch {batch_num + 1}: Inserted ' + result.insertedIds.length + ' documents');\n")
            f.write("var count = db.consultation_summaries.countDocuments({});\n")
            f.write("print('Total documents: ' + count);\n")
        
        print(f"  ✓ Created: {output_file} ({len(batch_docs)} documents)")
    
    print(f"\n{'=' * 80}")
    print("Done! Next steps:")
    print(f"{'=' * 80}")
    print(f"1. Run each batch file in VS Code MongoDB Playground")
    print(f"2. Start with: load_consultations_batch_1.mongodb")
    print(f"3. Run batches sequentially (1, 2, 3, ...)")
    print(f"\nOr run all at once with:")
    print(f"  for file in load_consultations_batch_*.mongodb; do")
    print(f"    echo 'Running $file...'")
    print(f"    # Right-click $file → Run MongoDB Playground")
    print(f"  done")

if __name__ == "__main__":
    main()

