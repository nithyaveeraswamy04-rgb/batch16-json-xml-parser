# Batch 16 – JSON and XML Feed Parser

## 1. Project Overview

This project implements Python-based parsing and data loading pipelines for semi-structured Life Sciences data received in JSON and XML formats.

The JSON pipeline processes cold-chain telemetry readings and identifies temperature compliance status. The XML pipeline processes supplier Advance Shipping Notices (ASN), extracts shipment details, and calculates line-item shipment values.

The extracted data is transformed into structured tabular records and loaded into PostgreSQL staging tables for further analysis and downstream processing.

## 2. Project Objectives

- Parse cold-chain telemetry data from JSON files.
- Parse supplier shipment information from XML files.
- Flatten nested and semi-structured data into structured records.
- Classify temperature readings based on defined compliance limits.
- Calculate shipment line-item values using quantity and unit cost.
- Load processed records into PostgreSQL staging tables.
- Maintain execution logs for monitoring pipeline activities and errors.

## 3. Project Structure

batch16-json-xml-parser/
│
├── config/
│   ├── settings.ini
│   └── settings.example.ini
│
├── data/
│   └── incoming/
│       ├── cold_chain_telemetry.json
│       └── supplier_asn.xml
│
├── logs/
│
├── sql/
│   └── create_semi_structured_tables.sql
│
├── src/
│   ├── parse_json_telemetry.py
│   └── parse_xml_asn.py
│
├── .gitignore
├── README.md
└── requirements.txt

## 4. Technologies Used

- Python
- PostgreSQL
- Pandas
- SQLAlchemy
- Psycopg2
- JSON
- XML ElementTree
- Logging

## 5. Input Data

### JSON – Cold Chain Telemetry

File: `data/incoming/cold_chain_telemetry.json`

Contains shipment information, carrier details, origin and destination information, timestamps, and temperature readings.

### XML – Supplier Advance Shipping Notice

File: `data/incoming/supplier_asn.xml`

Contains supplier information, ASN details, dispatch date, drug codes, batch numbers, shipped quantities, and unit costs.

## 6. Database Tables

The pipelines load the processed data into the following PostgreSQL staging tables:

`stg_json_cold_chain` - Stores structured cold-chain telemetry readings and compliance classifications. 
`stg_xml_supplier_asn` - Stores structured supplier ASN line items and calculated shipment values. 

The database schema is initialized using the SQL script:

`sql/create_semi_structured_tables.sql`

## 7. Data Processing Logic

### JSON Processing

The JSON parser extracts shipment-level information and expands the nested temperature readings into individual records.

Temperature compliance is classified using the configured limits:

- SAFE: Temperature between 2°C and 8°C.
- EXCURSION_BREACH: Temperature below 2°C or above 8°C.

### XML Processing

The XML parser extracts supplier and shipment information and converts each item into an individual structured record.

The shipment line value is calculated as:

`Line Total = Shipped Vials × Unit Cost`

## 8. Configuration

Database connection details, input file paths, SQL file location, log file location, and temperature compliance limits are maintained in:

`config/settings.ini`

Use `config/settings.example.ini` as the reference to create your own configuration file.

Update the database connection details according to your PostgreSQL setup.

**Note:** The actual `settings.ini` file contains environment-specific credentials and should not be committed to version control.

## 9. Installation and Execution

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Configure the Database

Create `config/settings.ini` using `config/settings.example.ini` and update the required settings.

Ensure that PostgreSQL is running and the configured database is accessible.

### Step 3: Execute the JSON Pipeline

```bash
python src/parse_json_telemetry.py
```

### Step 4: Execute the XML Pipeline

```bash
python src/parse_xml_asn.py
```

Both scripts establish a PostgreSQL connection, initialize the staging tables, process their respective input files, and load the resulting records into the database.

## 10. Execution Results

Both pipelines were executed successfully.

|        Pipeline          | Records Loaded | Execution Status |
|JSON Cold Chain Telemetry |       4        |    Successful    |
| XML Supplier ASN         |       3        |    Successful    |

### XML Shipment Valuation

Total shipment valuation calculated from the three ASN line items:

$162,600.00

## 11. Logging

Execution details are recorded in:

`logs/json_xml_parser.log`

The log captures:

- Pipeline start and completion.
- PostgreSQL connection status.
- Database table initialization.
- Input file reading and parsing.
- Number of records extracted.
- Database loading status.
- Processing results and errors.
- Database connection resource release.

## 12. Notes

- PostgreSQL is used as the target relational database.
- Both pipelines use transactional database loading.
- Staging tables are refreshed during each execution.
- Database credentials and environment-specific configuration files are excluded from version control.