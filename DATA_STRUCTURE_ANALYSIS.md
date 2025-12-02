# Data Structure Analysis

This document provides a detailed analysis of all data files in the project.

---

## Excel File: NPS Survey_Questions_CC_FS.xlsx

### Structure Assessment

The Excel file is a reference document showing survey questions and their answer options.

#### CC_Survey Questions Sheet
- Question cells are merged because each question has multiple answer options listed below
- 11 unique questions with their answer codes
- Structure: Question text in one row, answer codes in rows below (merged cells)
- This is a human-readable reference, not meant for database loading
- Example: Question 1 "Would you recommend..." has answer codes 0-10 listed in rows below

#### FS_Survey Questions Sheet
- Similar structure - questions with merged cells for answer options
- 13 unique questions with their answer codes
- Structure: Questions with answer codes listed below (merged cells)

#### Why Fewer Questions Than Rows
- Each question has multiple answer options (e.g., 0-10 scale = 11 rows)
- Question cells are merged vertically to span all answer option rows
- This is intentional design for readability, not a data quality issue

#### Recommendation
- Perfect as a reference document - keep in S3
- Don't load into databases - it's documentation, not transactional data
- Use for understanding survey structure - helpful for reports and documentation
- The actual survey responses are in CSV files - those are what you load

---

## CC NPS CSV Files Analysis

### File Comparison: `CC NPS raw_202510_1.csv` vs `CC NPS raw_202510_2.csv`

#### Schema Consistency
- Identical schema: Both files have exactly 58 columns
- Same date range: October 2025 (2025-10-01 to 2025-10-31)
- Same question numbers: Both contain questions 1-11 and 21
- Consistent structure: Both follow the same format

#### Data Format: LONG FORMAT
- Each row = one question response from one survey
- Each survey has multiple rows (one per question answered)
- File 1: ~8.2 questions per survey on average
- File 2: ~7.1 questions per survey on average

#### File Split Logic
- 6,126 surveys appear in BOTH files (overlapping)
- 3 surveys only in File 1
- 1 survey only in File 2
- Files are split by QUESTION TYPE, not by survey
- For the same survey, File 1 might have questions [2, 3, 6, 7, 9, 10]
- For the same survey, File 2 might have questions [1, 2, 4, 5, 8, 11, 21]
- Some questions overlap (e.g., Question 2 appears in both)

#### Question Distribution

**File 1: 50,000 rows**
- Question 2: 8,259 rows (16.5%) - Most common
- Question 8: 8,732 rows (17.5%) - Most common
- Other questions: ~3,200-3,400 rows each

**File 2: 43,233 rows**
- Question 2: 7,000 rows (16.2%)
- Question 8: 7,678 rows (17.8%)
- Other questions: ~2,800-3,000 rows each

#### NPS Distribution

**File 1:**
- Promoters: 42,006 (84.0%)
- Detractors: 5,309 (10.6%)
- Passive: 2,685 (5.4%)

**File 2:**
- Promoters: 36,156 (83.6%)
- Detractors: 4,707 (10.9%)
- Passive: 2,370 (5.5%)

### ETL Considerations

#### Merging Strategy
- When loading, merge both files
- Use `Servey_Target_No_` + `Question_No` as composite key
- Check for duplicates - same survey + same question might appear in both files
- If duplicate found, keep one (prefer File 1 or most recent)

#### Data Quality
- Missing serial numbers: ~40% (File 1: 61.5% have serial, File 2: 58.5%)
- Missing end user codes: ~1-2%
- Missing models: <0.1%
- All records have NPS scores

#### Recommended ETL Approach
```python
# Load both files
cc1 = pd.read_csv('CC NPS raw_202510_1.csv')
cc2 = pd.read_csv('CC NPS raw_202510_2.csv')

# Combine
cc_combined = pd.concat([cc1, cc2])

# Remove duplicates (same survey + same question)
cc_combined = cc_combined.drop_duplicates(
    subset=['Servey_Target_No_', 'Question_No'],
    keep='first'  # or 'last' depending on preference
)

# Then proceed with normal ETL
```

### Data Structure Summary

```
Total Surveys: ~6,129 unique surveys
Total Rows: 93,233 (50,000 + 43,233)
Average Questions per Survey: ~7-8 questions
Questions per Survey Range: Varies (not all surveys answer all questions)

Key Fields:
- Servey_Target_No_: Unique survey identifier
- Question_No: Question number (1-11, 21)
- Answer_Code: Response code
- NPS: NPS category (Promoter/Detractor/Passive)
- _End_User_Code: Customer ID
- _Serial_No: Product serial number (60% populated)
```

---

## Field Service Files Analysis

### FS IW raw_202510.csv: Structure Assessment

#### Characteristics
- Clean, simple structure: 8 columns, one row per repair
- No duplicates: Each `GSFS_Receipt_No_` is unique (46,569 unique repairs)
- Complete key fields: All essential fields populated
- Minimal missing data: Only 27.4% missing symptom descriptions (acceptable)

#### Data Quality
```
Total Rows: 46,569
Columns: 8
- FO_Date: 100% populated
- GSFS_Receipt_No_: 100% populated (unique)
- SVC_Type_Code: 100% populated
- Primary_Repair_Code: 100% populated
- Primary_Repair_Desc: 100% populated
- Model_Code: 100% populated
- Serial_No: 100% populated
- Receipt_Detail_Symptom: 72.6% populated (27.4% missing - acceptable)
```

#### ETL Notes
- Straightforward loading - one row per repair
- Use GSFS_Receipt_No_ as primary key for repairs table
- Link to products via Serial_No or Model_Code
- No deduplication needed

---

### FS NPS raw_202510.csv: Structure Assessment

#### Characteristics
- Consistent schema: 43 columns
- Long format data: One row per question response (like CC NPS)
- Complete surveys: 5,999 unique surveys, ~12 questions per survey
- Good linkage: GSFS_Receipt_No_ links to FS IW data

#### Data Quality
```
Total Rows: 71,994
Unique Surveys (RNN): 5,999
Average Questions per Survey: 12.0

Question Distribution:
- Questions 1-10: 5,999 responses each (all surveys)
- Question 11: 864 responses (some surveys)
- Question 12: 5,139 responses (most surveys)
- Question 13: 5,137 responses (most surveys)
- Question 14: 5,999 responses (all surveys)
```

#### Missing Data (Expected)
- RTAT: 100% missing (not used)
- standardized_ship_to_name: 100% missing (not used)
- RTAT_3D_City: 75.9% missing (optional field)
- ASM/RSM: 44% missing (hierarchy data, similar to CC data)
- Answer_Code: 37.7% missing (open-ended questions don't have codes)
- Answer_Desc: 28.7% missing (some questions are numeric only)

#### Relationship with FS IW
- FS IW: 46,569 repairs
- FS NPS: 5,999 surveys (linked to repairs)
- Overlap: 4,206 repairs have NPS surveys (9.0% of repairs)
- Note: Not all repairs get NPS surveys (expected - only some customers respond)

#### ETL Notes
- Long format: One row per question response
- Use RNN as survey identifier (similar to Servey_Target_No_ in CC)
- Link to repairs via GSFS_Receipt_No_
- Store in surveys table with repair_id foreign key
- No deduplication needed - each row is unique

---

## Recommendations

### For Excel File
1. Keep in S3 for reference - don't load into database
2. Use for documentation - understand survey structure
3. Parse manually if needed - extract question text for reports

### For CC NPS CSV Files
1. Merge both files during ETL
2. Deduplicate using (Servey_Target_No_, Question_No) composite key
3. Handle missing serial numbers - ~40% are missing
4. Preserve all question responses - each row is important
5. Use Servey_Target_No_ as primary key for service_interactions table
6. Store Question_No + Answer in surveys table (one row per question response)

### Database Design Impact
- **service_interactions table**: One row per survey (use Servey_Target_No_ as PK)
- **surveys table**: One row per question response (multiple rows per survey)
- **Foreign key**: surveys.interaction_id → service_interactions.interaction_id

---

## ETL Script Updates

The existing `load_cc_nps.py` script should:
1. Load both CSV files
2. Merge them
3. Deduplicate based on (Servey_Target_No_, Question_No)
4. Then proceed with normal loading
