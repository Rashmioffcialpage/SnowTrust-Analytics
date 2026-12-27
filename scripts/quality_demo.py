import argparse
from pathlib import Path

import snowflake.connector
import yaml

parser = argparse.ArgumentParser()
parser.add_argument("action", choices=["inject", "repair"])
args = parser.parse_args()

root = Path(__file__).resolve().parents[1]
profiles = yaml.safe_load((root / "profiles.yml").read_text())
profile = profiles["snowtrust"]
config = profile["outputs"][profile["target"]]

connection = snowflake.connector.connect(
    account=config["account"],
    user=config["user"],
    private_key_file=config["private_key_path"],
    role=config["role"],
    warehouse=config["warehouse"],
    database="SNOWTRUST",
    session_parameters={"QUERY_TAG": "snowtrust_quality_demo"},
)

try:
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE SCHEMA IF NOT EXISTS SNOWTRUST.DQ_DEMO"
        )

        if args.action == "inject":
            # Reset only the isolated demo copies.
            for table in [
                "CUSTOMERS", "OPPORTUNITIES", "SUBSCRIPTIONS",
                "PRODUCT_USAGE_DAILY", "INVOICES",
            ]:
                cursor.execute(
                    f"CREATE OR REPLACE TABLE SNOWTRUST.DQ_DEMO.{table} "
                    f"CLONE SNOWTRUST.RAW.{table}"
                )

            cursor.execute("""
                INSERT INTO SNOWTRUST.DQ_DEMO.INVOICES
                SELECT *
                FROM SNOWTRUST.RAW.INVOICES
                WHERE INVOICE_ID = 'I001'
            """)
            print("Injected a duplicate invoice into DQ_DEMO only.")
            print("Next: run the isolated dbt source tests.")
        else:
            cursor.execute("""
                CREATE OR REPLACE TABLE SNOWTRUST.DQ_DEMO.INVOICES
                CLONE SNOWTRUST.RAW.INVOICES
            """)
            print("Restored the demo invoice table from the clean source.")

        cursor.execute("""
            SELECT COUNT(*) AS ROW_COUNT,
                   COUNT(DISTINCT INVOICE_ID) AS DISTINCT_INVOICES
            FROM SNOWTRUST.DQ_DEMO.INVOICES
        """)
        total, distinct = cursor.fetchone()
        print(f"Demo invoice rows: {total}; distinct IDs: {distinct}")
finally:
    connection.close()
