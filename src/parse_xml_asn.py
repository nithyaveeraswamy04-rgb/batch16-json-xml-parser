import logging
import configparser

import xml.etree.ElementTree as ET

from pathlib import Path

import pandas as pd

from sqlalchemy import create_engine, URL, text


# --------------------------------------------------
# 1. PROJECT PATH AND CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parents[1]

config = configparser.ConfigParser()

config_file = BASE_DIR / "config" / "settings.ini"

config.read(config_file)


xml_file = BASE_DIR / config["paths"]["xml_input_file"]

sql_file = BASE_DIR / config["paths"]["sql_init_file"]

log_file = BASE_DIR / config["paths"]["log_file"]


# --------------------------------------------------
# 2. LOGGING CONFIGURATION
# --------------------------------------------------

log_file.parent.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_file, encoding="utf-8"),
        logging.StreamHandler()
    ],
    force=True
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# 3. DATABASE CONNECTION
# --------------------------------------------------

def connect_database():

    logger.info("Initializing PostgreSQL database connection...")

    db_url = URL.create(
        drivername="postgresql+psycopg2",
        username=config["database"]["user"],
        password=config["database"]["password"],
        host=config["database"]["host"],
        port=config.getint("database", "port"),
        database=config["database"]["dbname"]
    )

    engine = create_engine(db_url, pool_pre_ping=True)

    with engine.connect() as conn:

        conn.execute(text("SELECT 1"))

    logger.info(
        "Successfully connected to PostgreSQL database: %s",
        config["database"]["dbname"]
    )

    return engine


# --------------------------------------------------
# 4. DATABASE SCHEMA INITIALIZATION
# --------------------------------------------------

def initialize_tables(engine):

    logger.info("Initializing PostgreSQL staging tables...")

    sql_script = sql_file.read_text(encoding="utf-8")

    with engine.begin() as conn:

        conn.exec_driver_sql(sql_script)

    logger.info("Database staging tables initialized successfully.")


# --------------------------------------------------
# 5. XML DOCUMENT INGESTION
# --------------------------------------------------

def read_xml_file():

    logger.info("Reading XML supplier ASN feed: %s", xml_file.name)

    try:

        tree = ET.parse(xml_file)

        root = tree.getroot()

        logger.info("XML document parsed successfully.")

        return root

    except ET.ParseError:

        logger.exception("Malformed XML document. Parsing failed.")

        return None

    except OSError:

        logger.exception("Unable to read XML input file.")

        return None


# --------------------------------------------------
# 6. XML ATTRIBUTE AND ELEMENT EXTRACTION
# --------------------------------------------------

def flatten_asn(root):

    records = []

    asn_id = root.get("asn_id")

    supplier_name = root.get("supplier")

    shipment_header = root.find("ShipmentHeader")

    if shipment_header is None:

        logger.error("ShipmentHeader element is missing.")

        return records

    dispatch_date = shipment_header.get("dispatch_date")

    items = root.findall("./Items/Item")

    for item in items:

        drug_code = item.findtext("drug_code", default="").strip()

        batch_no = item.findtext("batch_no", default="").strip()

        shipped_vials = int(
            item.findtext("shipped_vials", default="0")
        )

        unit_cost_usd = float(
            item.findtext("unit_cost_usd", default="0")
        )

        line_total_usd = round(
            shipped_vials * unit_cost_usd,
            2
        )

        record = {

            "asn_id": asn_id,

            "supplier_name": supplier_name,

            "dispatch_date": dispatch_date,

            "drug_code": drug_code,

            "batch_no": batch_no,

            "shipped_vials": shipped_vials,

            "unit_cost_usd": unit_cost_usd,

            "line_total_usd": line_total_usd

        }

        records.append(record)

    logger.info(
        "XML flattening completed. Total line items extracted: %s",
        len(records)
    )

    return records


# --------------------------------------------------
# 7. TRANSACTIONAL DATABASE LOAD
# --------------------------------------------------

def load_records(engine, records):

    if not records:

        logger.warning("No XML records available for loading.")

        return

    df = pd.DataFrame(records)

    total_value = df["line_total_usd"].sum()

    logger.info("Starting transactional XML database load...")

    with engine.begin() as conn:

        conn.execute(
            text("TRUNCATE TABLE stg_xml_supplier_asn RESTART IDENTITY")
        )

        df.to_sql(
            name="stg_xml_supplier_asn",
            con=conn,
            if_exists="append",
            index=False
        )

    logger.info("XML database load completed successfully.")

    logger.info("Total records persisted: %s", len(df))

    logger.info("Total ASN shipment valuation: $%.2f", total_value)


# --------------------------------------------------
# 8. MAIN EXECUTION
# --------------------------------------------------

def main():

    engine = None

    try:

        logger.info("XML SUPPLIER ASN PIPELINE STARTED")

        engine = connect_database()

        initialize_tables(engine)

        root = read_xml_file()

        if root is None:
            return

        records = flatten_asn(root)

        load_records(engine, records)

        logger.info("XML SUPPLIER ASN PIPELINE COMPLETED")

    except Exception:

        logger.exception("XML supplier ASN pipeline failed.")

    finally:

        if engine is not None:

            engine.dispose()

            logger.info("Database connection resources released.")


if __name__ == "__main__":

    main()