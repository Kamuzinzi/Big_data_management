# ETL Execution Order

This document outlines the correct order for executing ETL scripts to load data into the database.

## Execution Order

### Step 1: Create Database Tables (SQL)
**First, create the schema structure**

### Step 2: Run Python ETL Scripts
**Then, load data into those tables**

---

## Detailed Steps:

### **Step 1: Create Database Schema**

#### Option A: Using MySQL Workbench (Recommended)
1. Connect to your RDS instance in MySQL Workbench
2. Make sure you're using the right database:
   ```sql
   USE lg_customer_service;
   ```
3. Open the schema file:
   - File → Open SQL Script
   - Select: `schemas/mysql_schema_complete.sql`
4. Execute the script:
   - Click ⚡ Execute button (or Ctrl+Shift+Enter)
   - Wait for "All statements executed successfully"
5. Verify tables created:
   ```sql
   SHOW TABLES;
   ```
   You should see: customers, products, agents, call_codes, service_interactions, repairs, survey_questions, survey_responses, etc.

#### Option B: Using Python Script
```bash
python3 run_schema.py
```

---

### **Step 2: Load Survey Questions (From Excel)**

**Why first?** Because `survey_responses` table has a foreign key to `survey_questions`

```bash
python3 scripts/etl/load_survey_questions_improved.py
```

This will:
- Read Excel file
- Parse questions and answer options
- Insert into `survey_questions` table

**Verify:**
```sql
SELECT COUNT(*) FROM survey_questions;
SELECT * FROM survey_questions LIMIT 5;
```

---

### **Step 3: Load Lookup Tables**

Load reference data that other tables depend on:

#### 3a. Load Call Codes
```bash
python3 scripts/etl/load_call_codes.py  # (if you create this)
```
Or load as part of CC NPS ETL (see below)

#### 3b. Load Repair Codes
```bash
python3 scripts/etl/load_repair_codes.py  # (if you create this)
```
Or load as part of FS IW ETL (see below)

---

### **Step 4: Load Master Data**

Load dimension tables (customers, products, agents):

#### 4a. Load CC NPS Data (includes customers, products, agents, call_codes)
```bash
python3 scripts/etl/load_cc_nps.py
```

This will load:
- `call_codes` (lookup table)
- `customers`
- `products`
- `agents`
- `service_interactions` (calls)
- `survey_responses` (CC survey answers)

**Verify:**
```sql
SELECT COUNT(*) FROM customers;
SELECT COUNT(*) FROM products;
SELECT COUNT(*) FROM service_interactions;
SELECT COUNT(*) FROM survey_responses;
```

---

### **Step 5: Load Field Service Data**

#### 5a. Load FS IW (Repairs)
```bash
python3 scripts/etl/load_fs_iw.py
```

This will load:
- `repair_codes` (lookup table)
- `repairs` (repair records)
- Additional `products` (if new products found)

**Verify:**
```sql
SELECT COUNT(*) FROM repairs;
```

#### 5b. Load FS NPS (Field Service Surveys)
```bash
python3 scripts/etl/load_fs_nps.py
```

This will load:
- `survey_responses` (FS survey answers, linked to repairs)

**Verify:**
```sql
SELECT COUNT(*) FROM survey_responses WHERE repair_id IS NOT NULL;
```

---

### **Step 6: Load Unstructured Data (NoSQL)**

Load AI summaries to DocumentDB/DynamoDB:

```bash
python3 scripts/etl/load_consultation_summaries.py  # (if you create this)
```

---

## Complete Execution Order Summary:

```
1. Create database schema (SQL)
   └─ Run mysql_schema_complete.sql

2. Load survey questions (Excel → MySQL)
   └─ python3 scripts/etl/load_survey_questions_improved.py

3. Load CC NPS data (CSV → MySQL)
   └─ python3 scripts/etl/load_cc_nps.py
   └─ Loads: call_codes, customers, products, agents, 
             service_interactions, survey_responses

4. Load FS IW data (CSV → MySQL)
   └─ python3 scripts/etl/load_fs_iw.py
   └─ Loads: repair_codes, repairs

5. Load FS NPS data (CSV → MySQL)
   └─ python3 scripts/etl/load_fs_nps.py
   └─ Loads: survey_responses (FS)

6. Load AI summaries (CSV → NoSQL)
   └─ Use csv_to_mongodb_batched.py to generate MongoDB playground scripts
   └─ Loads: DocumentDB consultation summaries
```

---

## Why This Order?

### Foreign Key Dependencies:
- `survey_responses` needs `survey_questions` (FK)
- `survey_responses` needs `service_interactions` or `repairs` (FK)
- `service_interactions` needs `customers`, `products`, `agents`, `call_codes` (FKs)
- `repairs` needs `products`, `repair_codes` (FKs)

### Loading Order Respects Dependencies:
1. **Lookup tables first** (call_codes, repair_codes, survey_questions)
2. **Dimension tables** (customers, products, agents)
3. **Fact tables** (service_interactions, repairs)
4. **Response tables** (survey_responses)

---

## Quick Checklist:

- [ ] Database schema created (tables exist)
- [ ] Survey questions loaded
- [ ] CC NPS data loaded
- [ ] FS IW data loaded
- [ ] FS NPS data loaded
- [ ] AI summaries loaded (NoSQL)
- [ ] All data verified

---

## Troubleshooting:

### Error: "Table doesn't exist"
→ Run schema creation first (Step 1)

### Error: "Foreign key constraint fails"
→ Check loading order - parent tables must exist first

### Error: "Duplicate entry"
→ Data already loaded - use `if_exists='replace'` or `if_exists='append'`

---

**Important**: Always create tables first, then load data.



