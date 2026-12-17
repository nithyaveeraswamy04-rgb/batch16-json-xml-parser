import json
import logging
import configparser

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


json_file = BASE_DIR / config["paths"]["json_input_file"]

sql_file = BASE_DIR / config["paths"]["sql_init_file"]

log_file = BASE_DIR / config["paths"]["log_file"]


MIN_TEMP = config.getfloat("compliance", "min_safe_temp_c")

MAX_TEMP = config.getfloat("compliance", "max_safe_temp_c")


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
# 5. JSON INGESTION
# --------------------------------------------------

def read_json_file():

    logger.info("Reading JSON telemetry feed: %s", json_file.name)

    try:

        with json_file.open("r", encoding="utf-8") as file:

            data = json.load(file)

        logger.info("JSON file parsed successfully.")

        return data

    except json.JSONDecodeError:

        logger.exception("Invalid JSON format. Parsing failed.")

        return None

    except OSError:

        logger.exception("Unable to read JSON input file.")

        return None


# --------------------------------------------------
# 6. FLATTEN NESTED JSON RECORDS
# --------------------------------------------------

def flatten_telemetry(data):

    records = []

    for shipment in data:

        shipment_id = shipment.get("shipment_id")

        carrier_name = (
            (shipment.get("carrier") or {}).get("name", "UNKNOWN")
        )

        route = shipment.get("route") or {}

        origin_hub = route.get("origin_hub", "UNKNOWN")

        destination_site = route.get("destination_site", "UNKNOWN")

        readings = shipment.get("readings") or []

        for reading in readings:

            temperature = float(reading["temp_celsius"])

            timestamp = reading["timestamp"]

            if temperature < MIN_TEMP or temperature > MAX_TEMP:

                compliance_status = "EXCURSION_BREACH"

            else:

                compliance_status = "SAFE"

            record = {

                "shipment_id": shipment_id,

                "carrier_name": carrier_name,

                "origin_hub": origin_hub,

                "destination_site": destination_site,

                "sensor_timestamp": timestamp,

                "temp_celsius": temperature,

                "compliance_status": compliance_status

            }

            records.append(record)

    logger.info(
        "JSON flattening completed. Total readings extracted: %s",
        len(records)
    )

    return records


# --------------------------------------------------
# 7. TRANSACTIONAL DATABASE LOAD
# --------------------------------------------------

def load_records(engine, records):

    if not records:

        logger.warning("No JSON records available for loading.")

        return

    df = pd.DataFrame(records)

    safe_count = (df["compliance_status"] == "SAFE").sum()

    breach_count = (
        df["compliance_status"] == "EXCURSION_BREACH"
    ).sum()

    logger.info("Starting transactional JSON database load...")

    with engine.begin() as conn:

        conn.execute(
            text("TRUNCATE TABLE stg_json_cold_chain RESTART IDENTITY")
        )

        df.to_sql(
            name="stg_json_cold_chain",
            con=conn,
            if_exists="append",
            index=False
        )

    logger.info("JSON database load completed successfully.")

    logger.info("Total records persisted: %s", len(df))

    logger.info("Safe readings: %s", safe_count)

    logger.info("Temperature excursions detected: %s", breach_count)


# --------------------------------------------------
# 8. MAIN EXECUTION
# --------------------------------------------------

def main():

    engine = None

    try:

        logger.info("JSON TELEMETRY PIPELINE STARTED")

        engine = connect_database()

        initialize_tables(engine)

        data = read_json_file()

        if data is None:
            return

        records = flatten_telemetry(data)

        load_records(engine, records)

        logger.info("JSON TELEMETRY PIPELINE COMPLETED")

    except Exception:

        logger.exception("JSON telemetry pipeline failed.")

    finally:

        if engine is not None:

            engine.dispose()

            logger.info("Database connection resources released.")


if __name__ == "__main__":

    main()