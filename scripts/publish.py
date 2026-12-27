import argparse
import fcntl
import json
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import snowflake.connector
import yaml

root = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser()
parser.add_argument("--source", choices=["RAW", "DQ_DEMO"], default="RAW")
args = parser.parse_args()

(root / "target").mkdir(exist_ok=True)
lock = (root / "target/publish.lock").open("w")
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    raise SystemExit("Another local publish is running.")

profiles = yaml.safe_load((root / "profiles.yml").read_text())
profile = profiles["snowtrust"]
config = profile["outputs"][profile["target"]]
run_id = "RUN_" + uuid.uuid4().hex.upper()
prefix = run_id + "_"
artifact_dir = root / "target" / run_id

connection = snowflake.connector.connect(
    account=config["account"],
    user=config["user"],
    private_key_file=config["private_key_path"],
    role=config["role"],
    warehouse=config["warehouse"],
    database="SNOWTRUST",
    session_parameters={"QUERY_TAG": f"snowtrust_publish:{run_id}"},
)

tables = ["GTM_EXECUTIVE_SUMMARY", "PIPELINE_BY_STAGE"]

def read_published(cursor):
    result = {}
    for table in tables:
        cursor.execute(
            f"SELECT * FROM SNOWTRUST.ANALYTICS.{table} ORDER BY 1"
        )
        result[table] = cursor.fetchall()
    return result

def record(status, message):
    data = {
        "run_id": run_id,
        "source": args.source,
        "status": status,
        "message": message,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "artifact_directory": str(artifact_dir),
    }
    temporary = root / "target/publish_status.tmp"
    temporary.write_text(json.dumps(data, indent=2))
    temporary.replace(root / "target/publish_status.json")
    print(f"\n{status} — {message}")

try:
    with connection.cursor() as cursor:
        before = read_published(cursor)

        # Freeze the source schema before testing or building.
        cursor.execute(
            f"CREATE SCHEMA SNOWTRUST.{prefix}RAW "
            f"CLONE SNOWTRUST.{args.source}"
        )

        command = [
            str(Path(sys.executable).parent / "dbt"),
            "build",
            "--profiles-dir", str(root),
            "--project-dir", str(root),
            "--vars", json.dumps({
                "raw_schema": prefix + "RAW",
                "schema_prefix": prefix,
            }),
            "--target-path", str(artifact_dir),
            "--log-path", str(root / "logs" / run_id),
        ]
        result = subprocess.run(command, cwd=root)

        if result.returncode != 0:
            unchanged = read_published(cursor) == before
            if not unchanged:
                raise RuntimeError(
                    "Published tables changed during validation. "
                    "Check for another writer."
                )
            record("BLOCKED", "Validation failed. Published tables unchanged.")
            raise SystemExit(1)

        artifact = json.loads(
            (artifact_dir / "run_results.json").read_text()
        )
        results = artifact["results"]
        tests = [
            item for item in results
            if item["unique_id"].startswith("test.")
        ]
        if not tests or any(
            item["status"] not in ("pass", "success")
            for item in results
        ):
            record("BLOCKED", "Build contained incomplete or unsuccessful results.")
            raise SystemExit(1)

        # Only DML inside this transaction; no CREATE or DROP statements.
        cursor.execute("BEGIN TRANSACTION")
        try:
            for table in tables:
                cursor.execute(
                    f"DELETE FROM SNOWTRUST.ANALYTICS.{table}"
                )
                cursor.execute(
                    f"INSERT INTO SNOWTRUST.ANALYTICS.{table} "
                    f"SELECT * FROM SNOWTRUST.{prefix}ANALYTICS.{table}"
                )
            cursor.execute("COMMIT")
        except Exception:
            cursor.execute("ROLLBACK")
            raise

        record(
            "PUBLISHED",
            f"{len(tests)} tests passed. Both dashboard tables updated.",
        )
finally:
    try:
        with connection.cursor() as cleanup:
            for suffix in ("ANALYTICS", "STAGING", "RAW"):
                cleanup.execute(
                    f"DROP SCHEMA IF EXISTS SNOWTRUST.{prefix}{suffix}"
                )
    except Exception as error:
        print(
            "Temporary schema cleanup failed:",
            type(error).__name__,
            file=sys.stderr,
        )
    finally:
        connection.close()
        lock.close()
