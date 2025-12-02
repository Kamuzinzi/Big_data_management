# Data Files Reference

Complete guide to all data files in the project.

---

## File Overview

| File | Rows | Columns | Structure | Status |
|------|------|---------|-----------|--------|
| **CC NPS raw_202510_1.csv** | 50,000 | 58 | Long format (1 row/question) | Good |
| **CC NPS raw_202510_2.csv** | 43,233 | 58 | Long format (1 row/question) | Good |
| **FS IW raw_202510.csv** | 46,569 | 8 | One row per repair | Excellent |
| **FS NPS raw_202510.csv** | 71,994 | 43 | Long format (1 row/question) | Good |
| **NPS Survey_Questions_CC_FS.xlsx** | 2 sheets | Reference doc | Questions + answers | Reference only |

**Total**: 5 files, ~211,796 records, ~216 MB

---

## File-by-File Details

### 1. Call Center NPS Data (2 files)
**Status**: Well-structured, need merging

- **Format**: Long format (one row per question response)
- **Action**: Merge both files, deduplicate by (Servey_Target_No_, Question_No)
- **Key Field**: `Servey_Target_No_` (survey identifier)
- **Linkage**: `_End_User_Code` (customer), `_Serial_No` (product)
- **Size**: 
  - CC NPS raw_202510_1.csv: 50,000 rows, 95.73 MB
  - CC NPS raw_202510_2.csv: 43,233 rows, 82.77 MB

### 2. Field Service In-Warranty Data
**Status**: Excellent - ready to load

- **File**: `FS IW raw_202510.csv`
- **Format**: One row per repair (simple, clean)
- **Action**: Direct load, no merging needed
- **Key Field**: `GSFS_Receipt_No_` (repair identifier)
- **Linkage**: `Serial_No` or `Model_Code` (product)
- **Size**: 46,569 rows, 4.59 MB

### 3. Field Service NPS Data
**Status**: Well-structured - ready to load

- **File**: `FS NPS raw_202510.csv`
- **Format**: Long format (one row per question response)
- **Action**: Direct load, no merging needed
- **Key Field**: `RNN` (survey identifier), `GSFS_Receipt_No_` (links to repairs)
- **Linkage**: Links to FS IW via `GSFS_Receipt_No_`
- **Size**: 71,994 rows, 33.21 MB

### 4. Survey Questions Excel File
**Status**: Perfect as reference document

- **File**: `NPS Survey_Questions_CC_FS.xlsx` (Excel file with 2 sheets)
- **Purpose**: Documentation/reference (not for database loading)
- **Structure**: Questions with merged cells for answer options (intentional design)
- **Action**: Keep in S3, use for documentation
- **Sheets**:
  - **Sheet 1: `CC_Survey Questions`** - Call Center survey questions
  - **Sheet 2: `FS_Survey Questions`** - Field Service survey questions

---

## Data Relationships

- **CC ↔ FS**: 427 products link via Serial_No
- **FS IW ↔ FS NPS**: 4,206 repairs have NPS surveys (9% response rate)
- **CC Surveys**: ~6,129 unique surveys across both files
- **FS Surveys**: 5,999 unique surveys

---

## Data Quality

- **CC NPS**: All records have NPS scores
- **FS IW**: All key fields populated
- **FS NPS**: Complete survey responses
- **Missing data**: Expected (serial numbers, hierarchy fields) - handle in ETL

---

## ETL Strategy

1. **CC NPS**: Merge files → Deduplicate → Load
2. **FS IW**: Direct load (simple)
3. **FS NPS**: Direct load (long format, handle like CC NPS)
4. **Excel**: Skip (reference only)

---

## S3 Bucket Structure (Recommended)

```
lg-customer-service-data-[your-name]/
├── raw/
│   ├── cc_nps/
│   │   ├── CC NPS raw_202510_1.csv
│   │   └── CC NPS raw_202510_2.csv
│   ├── fs_iw/
│   │   └── FS IW raw_202510.csv
│   ├── fs_nps/
│   │   └── FS NPS raw_202510.csv
│   └── survey_questions/
│       └── NPS Survey_Questions_CC_FS.xlsx
├── processed/
│   └── (processed/cleaned data files)
└── warehouse/
    └── (warehouse export files)
```

---

## Reading the Excel File in Python

```python
import pandas as pd

# Read both sheets
excel_file = 'NPS Survey_Questions_CC_FS.xlsx'

# Read Call Center questions
cc_questions = pd.read_excel(excel_file, sheet_name='CC_Survey Questions')
print("CC Questions:", cc_questions.head())

# Read Field Service questions
fs_questions = pd.read_excel(excel_file, sheet_name='FS_Survey Questions')
print("FS Questions:", fs_questions.head())
```

---

## Quick Stats

```
Total Records: 211,796
- CC NPS: 93,233 rows (merged)
- FS IW: 46,569 rows
- FS NPS: 71,994 rows

Total Size: ~216 MB
Data Quality: Excellent
Ready for ETL: Yes
```

---

All files are ready for use in the project.

