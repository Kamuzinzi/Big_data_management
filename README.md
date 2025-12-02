# LG Customer Service Big Data Project

## Quick Start (1 Week Timeline)

This project implements a complete big data solution using AWS services for LG Electronics customer service data analysis.

## Project Structure

```
project/
├── README.md                    # This file - project overview
├── NEXT_STEPS_AFTER_DATA_LOAD.md # Current status and next steps
├── DATA_FILES.md                # Complete data files reference
├── DATA_STRUCTURE_ANALYSIS.md   # Data structure explanation
├── ETL_EXECUTION_ORDER.md       # How data was loaded
├── SCHEMA_DESIGN_DECISIONS.md   # Schema design decisions
├── SCHEMA_REFERENCE.md          # Schema reference and column mappings
├── SURVEY_DATA_EXPLANATION.md   # Survey data details
├── schemas/                     # Database schemas
│   ├── mysql_schema_complete.sql  # Complete MySQL schema (use this!)
│   ├── warehouse_schema.sql    # Data warehouse schema
│   └── archive/                # Deprecated schema files
└── scripts/                     # Python scripts
    ├── etl/                    # ETL scripts
    ├── warehouse/              # Warehouse ETL
    └── feature/                # New feature code
```

## AWS Services Used

1. **Amazon RDS (MySQL)** - Relational database
2. **Amazon DocumentDB** (or DynamoDB) - NoSQL database
3. **Amazon S3** - Data lake / HDFS alternative
4. **EC2** (optional) - For running scripts

## Setup Instructions

### 1. Prerequisites

```bash
# Install Python packages
pip install pandas pymysql pymongo boto3 sqlalchemy python-docx
```

### 2. AWS Setup

1. Create RDS MySQL instance (db.t3.micro, free tier)
2. Create DocumentDB cluster (or use DynamoDB)
3. Create **one S3 bucket** with folders (raw/, processed/, warehouse/)
4. Upload **all 5 files** to S3 (4 CSV + 1 Excel with 2 sheets)
   - See `DATA_FILES.md` for details
5. Note all connection endpoints and credentials

### 3. Configure Connection

Create `config.py` (DO NOT commit to git):

```python
# config.py
RDS_ENDPOINT = "your-rds-endpoint.region.rds.amazonaws.com"
RDS_USER = "admin"
RDS_PASSWORD = "your-password"
RDS_DATABASE = "lg_customer_service"

DOCUMENTDB_ENDPOINT = "your-docdb-endpoint.docdb.amazonaws.com"
DOCUMENTDB_PORT = 27017
DOCUMENTDB_USER = "admin"
DOCUMENTDB_PASSWORD = "your-password"

S3_BUCKET_RAW = "lg-raw-data-yourname"
S3_BUCKET_PROCESSED = "lg-processed-data-yourname"
AWS_REGION = "us-east-1"
```

### 4. Run ETL Scripts

```bash
# Load data to MySQL
python scripts/etl/load_cc_nps.py
python scripts/etl/load_fs_iw.py
python scripts/etl/load_fs_nps.py

# Load to DocumentDB
python scripts/etl/load_consultation_summaries.py

# Build data warehouse
python scripts/warehouse/build_warehouse.py
```

## Team Collaboration

- **AWS IAM**: Create users for each teammate
- **Git**: Use GitHub/GitLab for code sharing
- **Credentials**: Share via AWS Secrets Manager or secure channel

## Timeline

See `ETL_EXECUTION_ORDER.md` for step-by-step execution order.

## Cost Estimate

~$50-75 for 1 week (mostly DocumentDB, RDS free tier eligible)

## Next Steps

1. Read `NEXT_STEPS_AFTER_DATA_LOAD.md` for current status and next steps
2. Review `DATA_FILES.md` to understand your data
3. Check `SCHEMA_REFERENCE.md` for schema details
4. Follow `ETL_EXECUTION_ORDER.md` for execution order
5. Create database schemas using `schemas/mysql_schema_complete.sql`
6. Run ETL scripts
7. Build data warehouse using `schemas/warehouse_schema.sql`
8. Develop new feature
9. Write report

## Documentation

Key documentation files:
- **DATA_FILES.md** - Complete reference for all data files
- **SCHEMA_REFERENCE.md** - Schema design, column mappings, and coverage
- **DATA_STRUCTURE_ANALYSIS.md** - Detailed data structure explanation
- **SCHEMA_DESIGN_DECISIONS.md** - Design decisions and rationale
- **ETL_EXECUTION_ORDER.md** - Step-by-step execution guide
- **SURVEY_DATA_EXPLANATION.md** - Survey data details

---

**Note**: Keep this README updated as you progress!

