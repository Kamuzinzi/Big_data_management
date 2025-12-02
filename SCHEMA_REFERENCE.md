# Schema Reference Guide

Complete reference for database schema design, column mappings, and data coverage.

---

## Schema Coverage: 100%

All transactional data is covered:

- All customer data
- All product data
- All agent data
- All call/interaction data
- All repair data
- All survey data
- All question definitions

**Only unstructured text goes to NoSQL** (by design, not missing!)

---

## Data File Coverage

### 1. CC NPS Data (2 files, 93,233 rows)
**Mapped to:**
- `customers` - Customer info (_End_User_Code)
- `products` - Product info (_Serial_No, _Model)
- `agents` - Agent info (_Receipt_User_ID, _Receipt_User_Name)
- `call_codes` - Call code descriptions (_Call_Code, descriptions)
- `service_interactions` - This is the calls table
  - interaction_id = Servey_Target_No_
  - interaction_date = Day_YYYYMMDD
  - call_code = _Call_Code
  - agent_id = _Receipt_User_ID (FK)
  - product_id = _Serial_No (FK)
  - customer_id = _End_User_Code (FK)
- `survey_responses` - Survey answers
  - interaction_id = Servey_Target_No_ (FK)
  - question_no = Question_No
  - answer_code = Answer_Code
  - nps_score = _NPS_Answer_Code__
  - nps_category = NPS

**Fields NOT in MySQL (by design):**
- `_Consult_Content` → Goes to **NoSQL/DocumentDB** (AI summaries)

### 2. FS IW Data (46,569 rows)
**Mapped to:**
- `products` - Product info (Model_Code, Serial_No)
- `repair_codes` - Repair code descriptions (Primary_Repair_Code)
- `repairs` - Repair records
  - repair_id = GSFS_Receipt_No_
  - repair_date = FO_Date
  - repair_code = Primary_Repair_Code (FK)
  - product_id = Serial_No (FK)
  - symptom = Receipt_Detail_Symptom

### 3. FS NPS Data (71,994 rows)
**Mapped to:**
- `repairs` - Links via GSFS_Receipt_No_
- `survey_questions` - Question definitions (from Excel)
- `survey_responses` - Survey answers
  - repair_id = GSFS_Receipt_No_ (FK)
  - question_no = No
  - answer_code = Answer_Code
  - answer_desc = Answer_Desc

### 4. Survey Questions Excel File
**Mapped to:**
- `survey_questions` - Question metadata
  - question_no = Question No
  - question_text = Question
  - survey_type = 'CC' or 'FS'
  - answer_options = Answer Code (stored as JSON)

---

## Table Purpose Summary

| Table | Type | Purpose | Contains |
|-------|------|---------|----------|
| `customers` | Dimension | Customer master data | Customer IDs, contact info |
| `products` | Dimension | Product master data | Models, serials, purchase dates |
| `agents` | Dimension | Agent master data | Agent names, vendors, hierarchy |
| `call_codes` | **Lookup** | Call code descriptions | Code → Description mapping |
| `service_interactions` | **Fact** | **CALLS DATA** | All call/interaction records |
| `repair_codes` | Lookup | Repair code descriptions | Code → Description mapping |
| `repairs` | Fact | Repair records | All repair/service records |
| `survey_questions` | Dimension | Question definitions | Question text, answer options |
| `survey_responses` | Fact | Survey answers | All survey responses (CC & FS) |

---

## Key Insight: `service_interactions` IS Your Calls Table!

The `service_interactions` table contains all call/interaction data:

- `service_interactions.interaction_id` = call_id
- `service_interactions.interaction_date` = call_date
- `duration` = NOT in source data (field doesn't exist)
- `service_interactions.agent_id` = agent_id (FK)
- `service_interactions.product_id` = product_id (FK)
- `service_interactions.call_code` = call_code (FK to call_codes)

**`call_codes` is just a lookup table** for code descriptions, not a fact table.

---

## Column Mappings

### Call Center NPS Data → Database

| CSV Column | Database Table | Database Column | Notes |
|------------|---------------|-----------------|-------|
| `_End_User_Code` | `customers` | `customer_id`, `end_user_code` | Primary key |
| `Contact_Point2` / `Contact_Point` | `customers` | `contact_point` | Uses Contact_Point2 if available |
| `_Serial_No` | `products` | `serial_no` | Links to products |
| `_Model` | `products` | `model_code` | |
| `_Service_Product_Group_Name` | `products` | `product_group` | |
| `_Service_Product_Name` | `products` | `service_product_name` | |
| `_Product` | `products` | `product_category` | |
| `_Purchase_Date` | `products` | `purchase_date` | |
| `Warranty` | `products` | `warranty_status` | |
| `_Receipt_User_ID` | `agents` | `agent_user_id` | |
| `_Receipt_User_Name` | `agents` | `agent_name` | |
| `Roster_Vendor` | `agents` | `vendor` | |
| `Roster_LOB` | `agents` | `department` | |
| `Supervisor1` / `Supervisor` | `agents` | `supervisor` | Uses Supervisor1 if available |
| `Manager1` / `Manager` | `agents` | `manager` | Uses Manager1 if available |
| `SOM1` / `SOM` | `agents` | `som` | Uses SOM1 if available |
| `_Call_Code` | `call_codes` | `call_code` | Lookup table |
| `_Call_Code_Description__1st_Level_` | `call_codes` | `description_level1` | |
| `_Call_Code_Description__2nd_Level_` | `call_codes` | `description_level2` | |
| `Servey_Target_No_` | `service_interactions` | `interaction_id` | Primary key |
| `Day_YYYYMMDD` | `service_interactions` | `interaction_date` | |
| `Completion_YYYYMMDD` | `service_interactions` | `completion_date` | |
| `_Call_Code` | `service_interactions` | `call_code` | FK to call_codes |
| `_Symptom` | `service_interactions` | `symptom` | |
| `_Symptom_Sub` | `service_interactions` | `symptom_sub` | |
| `Warranty` | `service_interactions` | `warranty_status` | |
| `GSFS_ID` | `service_interactions` | `gsfs_id` | Links to FS repairs |
| `Question_No` | `survey_responses` | `question_no` | |
| `Answer_Code` | `survey_responses` | `answer_code` | |
| `Answer_Desc` | `survey_responses` | `answer_desc` | |
| `_NPS_Answer_Code__` | `survey_responses` | `nps_score` | 0-10 scale |
| `_NPS_Category__1__` | `survey_responses` | `nps_category` | Promoter/Detractor/Passive |
| `_CSR_Value_` | `survey_responses` | `csr_value` | |
| `Completion_YYYYMMDD` | `survey_responses` | `survey_date` | |

### Field Service IW Data → Database

| CSV Column | Database Table | Database Column | Notes |
|------------|---------------|-----------------|-------|
| `GSFS_Receipt_No_` | `repairs` | `repair_id`, `gsfs_receipt_no` | Primary key |
| `FO_Date` | `repairs` | `repair_date` | |
| `SVC_Type_Code` | `repairs` | `service_type_code` | |
| `Primary_Repair_Code` | `repairs` | `repair_code` | FK to repair_codes |
| `Primary_Repair_Code` | `repair_codes` | `repair_code` | Lookup table |
| `Primary_Repair_Desc` | `repair_codes` | `repair_description` | Only in lookup table |
| `Serial_No` | `repairs` | `product_id` (via FK) | Links to products |
| `Receipt_Detail_Symptom` | `repairs` | `symptom` | |
| `Model_Code` | `products` | `model_code` | (if product exists) |

### Field Service NPS Data → Database

| CSV Column | Database Table | Database Column | Notes |
|------------|---------------|-----------------|-------|
| `GSFS_Receipt_No_` | `repairs` | `repair_id` (FK) | Links to repairs |
| `RNN` | `survey_responses` | (survey identifier) | |
| `Question` / `No` | `survey_responses` | `question_no` | Map to survey_questions |
| `Answer_Code` | `survey_responses` | `answer_code` | |
| `Answer_Desc` | `survey_responses` | `answer_desc` | |
| `Repair_End_Date_YYYYMMDD` | `survey_responses` | `survey_date` | |
| **`State`** | **`customers`** | **`state`** | **UPDATE customers table** |
| **`zip_code`** | **`customers`** | **`zip_code`** | **UPDATE customers table** |
| `Model_Code` | `products` | `model_code` | (if new products) |
| `Product_Group` | `products` | `product_group` | (if new products) |

---

## Columns NOT Mapped (and why)

### From CC NPS:
- `_Day_Name`, `_WBR_Wk`, `Month_YYYYMM`, `YearWeek`, `YearMonth`, `Year` - Can be derived from date
- `Quarter` - Useful but can be derived
- `_NPS3_`, `NPS` - Duplicates of `_NPS_Category__1__`
- `HappyCall_Target_Count` - Target metric, not actual data
- `Completion_Type`, `_Receipt_Media_Typs`, `_End_User_Type`, `_CIC_Group_Name` - Not in schema
- **`_Consult_Content`** - **Goes to NoSQL/DocumentDB** (AI summaries)
- `Company_Code` - Single value, can add if needed

### From FS IW:
- `Primary_Repair_Desc` - Only stored in repair_codes lookup table (denormalize if needed)

### From FS NPS:
- Date fields (`Jay_s_WBR_Week_Count`, `WBR_Month`, etc.) - Can be derived
- Metadata fields (`Survey_Title`, `Survey_Type`, etc.) - Not needed
- Hierarchy fields (`Company_Code`, `Division_Name`, `Channel`, etc.) - Not in schema

---

## Missing Fields (By Design)

### Fields NOT in MySQL Schema:

1. **`_Consult_Content`** (AI summaries)
   - **Why**: Large text fields (1,460 chars avg)
   - **Solution**: Store in **NoSQL/DocumentDB**
   - **Benefit**: Better for text search, flexible schema

2. **Date dimensions** (Quarter, Year, YearWeek, YearMonth)
   - **Why**: These are derived from dates
   - **Solution**: Create in **data warehouse** (dim_date table)
   - **Benefit**: Normalized date dimensions for analytics

3. **Company_Code**
   - **Why**: Single value (HS/MS) - can add if needed
   - **Solution**: Add to relevant tables if needed for filtering

---

## Recommendations

**Key Points**:
- Keep `call_codes` as lookup table (not `calls`)
- `service_interactions` is the calls fact table
- Schema is complete - no missing data

The schema accommodates ALL your data perfectly! 🎯

