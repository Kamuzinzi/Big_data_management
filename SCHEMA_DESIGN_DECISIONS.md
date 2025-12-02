# Schema Design Decisions

This document outlines the key design decisions made for the database schema.

---

## Overview

The schema supports both Call Center (CC) and Field Service (FS) data with a normalized structure that enables efficient querying and analytics.

---

## Core Design Principles

### 1. Customer Journey Table

**Decision**: Customer journey table is optional and can be created later if needed.

**Rationale**:
- 427 products appear in both CC and FS datasets (via serial numbers)
- This represents ~12% of CC products and ~1% of FS products
- Some customers use both systems, but not all
- Can be created later via ETL or SQL views
- Useful for advanced analytics, but not critical for basic requirements

**Implementation**: Keep as optional table (CREATE TABLE IF NOT EXISTS) - can skip populating it initially.

---

### 2. Survey Questions Table

**Decision**: Create `survey_questions` table to store question metadata from Excel file.

**Rationale**:
- CC CSV files contain `Question_No` (1, 2, 3, etc.) but not the actual question text
- The Excel file (`NPS Survey_Questions_CC_FS.xlsx`) contains the question text
- Storing question metadata separately enables:
  - Question text stored once (normalized design)
  - Easier querying (join questions to responses)
  - Support for both CC and FS surveys
  - Flexibility to add new questions without changing response structure

**Implementation**: Load question definitions from Excel file into `survey_questions` table.

---

### 3. Unified Survey Schema

**Decision**: `survey_responses` table supports both CC and FS surveys.

**Rationale**:
- Both CC and FS have surveys and need the same structure
- CC surveys: Linked to `service_interactions` via `interaction_id`
- FS surveys: Linked to `repairs` via `repair_id`
- Constraint ensures one or the other (not both)

**Implementation**: 
- `survey_responses` table includes both `interaction_id` and `repair_id` fields
- Foreign key constraints ensure data integrity
- Check constraint ensures only one is populated per row

---

### 4. Table Naming: `call_codes` vs `calls`

**Decision**: Use `call_codes` as lookup table name (not `calls`).

**Rationale**:
- `call_codes` clearly indicates it's a lookup/reference table
- `service_interactions` is the fact table containing actual call/interaction data
- This naming convention distinguishes lookup tables from fact tables

---

### 5. Survey Tables Structure

**Decision**: Create both `survey_questions` and `survey_responses` tables.

**Rationale**:
- **Normalized design**: Question text stored once
- **Easier to query**: Join questions to responses
- **Supports both CC and FS**: `survey_type` field distinguishes survey types
- **Flexible**: Can add new questions without changing response structure

**Benefits**:
- Question metadata stored once (normalized)
- Easy to query questions with responses
- Supports both CC and FS surveys
- Flexible for adding new questions

---

## Schema Structure

### Core Tables

1. **customers** - Customer information
2. **products** - Product information
3. **agents** - Agent information
4. **call_codes** - Call code lookup table
5. **service_interactions** - CC interactions (calls)
6. **repair_codes** - Repair code lookup table
7. **repairs** - FS repair records

### Survey Tables

8. **survey_questions** - Question definitions (from Excel)
   - Stores question text, answer options
   - Supports both CC and FS (survey_type field)
   
9. **survey_responses** - Actual survey responses
   - Links to questions (question_id)
   - Links to interactions (CC) OR repairs (FS)
   - Stores answers, NPS scores, etc.

### Optional Tables

10. **customer_journey** - Optional, for advanced analytics

---

## Loading Survey Questions from Excel

The `load_survey_questions_improved.py` script handles loading questions from Excel:

```python
import pandas as pd

# Read CC questions
cc_questions = pd.read_excel('NPS Survey_Questions_CC_FS.xlsx', 
                            sheet_name='CC_Survey Questions')

# Read FS questions  
fs_questions = pd.read_excel('NPS Survey_Questions_CC_FS.xlsx',
                             sheet_name='FS_Survey Questions')

# Process and load into survey_questions table
# - Extract question_no, question_text
# - Parse answer_options (store as JSON)
# - Set survey_type = 'CC' or 'FS'
```

---

## Schema Evolution

| Component | Initial Design | Final Design | Reason |
|------------|------------|--------|
| `call_codes` | `call_codes` | `call_codes` | Clear lookup table naming |
| Survey structure | Single table | `survey_questions` + `survey_responses` | Better normalization |
| `customer_journey` | Required | Optional | Can be added later if needed |

---

## Recommended Implementation Order

1. Use `mysql_schema_complete.sql` for schema creation
2. Load survey questions first (from Excel file)
3. Then load survey responses (from CSV files)
4. Skip customer_journey initially (can add later if needed)

---

## Summary

The schema design prioritizes:
- **Normalization**: Reduces data redundancy
- **Flexibility**: Supports both CC and FS data
- **Scalability**: Easy to extend with new tables or fields
- **Query Performance**: Proper indexing and foreign key relationships
