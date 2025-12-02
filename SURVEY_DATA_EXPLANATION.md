# Survey Data Explanation

This document explains the distinction between survey questions (metadata) and survey responses (data).

---

## Overview

There are two separate components in the survey system:

1. **`survey_questions`** = Question definitions (metadata)
   - Source: Excel file (`NPS Survey_Questions_CC_FS.xlsx`)
   - Contains: Question text, answer options
   - Loaded ONCE from Excel

2. **`survey_responses`** = Actual survey answers (data)
   - Source: CSV files (CC NPS and FS NPS CSV files)
   - Contains: What customers actually answered
   - Loaded from existing CSV files

---

## Survey Questions (Metadata) - From Excel

### Structure in Excel

- Question 1: "Would you recommend..." (merged cell spanning 11 rows)
- Answer options listed vertically:
  - 0 (I wouldn't recommend it at all.)
  - 1 through 9
  - 10 (I would highly recommend it)

### Loading Process

Use the Python script `load_survey_questions_improved.py`:
- Reads Excel file directly
- Parses merged cells automatically
- Extracts question text and answer options
- Stores in `survey_questions` table

**Note**: No manual CSV creation needed - the script handles Excel parsing automatically.

---

## Survey Responses (Data) - From CSV Files

### Structure in CSV

The CC NPS CSV files contain:
- `Servey_Target_No_` = Survey ID
- `Question_No` = Question number (1, 2, 3, etc.)
- `Answer_Code` = What customer answered
- `_NPS_Answer_Code__` = NPS score (0-10)

### Example Data

```
Servey_Target_No_    Question_No    Answer_Code    _NPS_Answer_Code__
CNN251004802038      10             Nothing         10
CNN251004802038      2              Cost and policy NaN
CNN251004802038      3              Yes             NaN
```

### Loading Process

Use ETL scripts (`load_cc_nps.py`, `load_fs_nps.py`):
- Reads from existing CSV files
- Maps to `survey_responses` table
- Links to `survey_questions` via `question_no`

**Note**: No manual CSV creation needed - responses come directly from source CSV files.

---

## Data Flow

```
Excel File (Questions)
    ↓
[load_survey_questions_improved.py]
    ↓
survey_questions table
    (Question definitions)

CSV Files (Responses)
    ↓
[load_cc_nps.py / load_fs_nps.py]
    ↓
survey_responses table
    (Actual answers)
    ↓
Links to survey_questions via question_no
```

---

## Example Data Structure

### survey_questions table

```
question_id | question_no | question_text                                    | survey_type | answer_options
1           | 1           | Would you recommend...                          | CC          | ["0", "1", "2", ..., "10"]
2           | 2           | Why did you choose the above score?             | CC          | ["Cost and policy", "Others", ...]
```

### survey_responses table

```
response_id | interaction_id      | question_no | answer_code        | nps_score
1           | CNN251004802038     | 1           | 10                 | 10
2           | CNN251004802038     | 2           | Cost and policy    | NULL
3           | CNN251004802038     | 3           | Yes                | NULL
```

---

## Summary

| Component | Source | Loading Script | Target Table |
|-----------|--------|----------------|--------------|
| **Question definitions** | Excel file | `load_survey_questions_improved.py` | `survey_questions` |
| **Actual responses** | CSV files | `load_cc_nps.py` / `load_fs_nps.py` | `survey_responses` |

**Key Points**:
- No manual CSV creation needed
- Scripts handle merged cells automatically
- Everything comes from existing files
- Questions and responses are stored separately for normalization
