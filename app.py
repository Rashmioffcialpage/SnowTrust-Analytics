import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import snowflake.connector
import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parent

st.set_page_config(
    page_title="SnowTrust | Analytics",
    page_icon="❄️",
    layout="wide",
)

@st.cache_data(ttl=60)
def load_analytics():
    profiles = yaml.safe_load((ROOT / "profiles.yml").read_text())
    profile = profiles["snowtrust"]
    config = profile["outputs"][profile["target"]]

    connection = snowflake.connector.connect(
        account=config["account"],
        user=config["user"],
        private_key_file=config["private_key_path"],
        role="SNOWTRUST_READER",
        warehouse=config["warehouse"],
        database=config["database"],
        schema="ANALYTICS",
        session_parameters={"QUERY_TAG": "snowtrust_dashboard"},
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute("USE SECONDARY ROLES NONE")
            cursor.execute(
                "SELECT * FROM SNOWTRUST.ANALYTICS.GTM_EXECUTIVE_SUMMARY"
            )
            summary = pd.DataFrame(
                cursor.fetchall(),
                columns=[column[0] for column in cursor.description],
            )
            cursor.execute(
                "SELECT * FROM SNOWTRUST.ANALYTICS.PIPELINE_BY_STAGE"
            )
            stages = pd.DataFrame(
                cursor.fetchall(),
                columns=[column[0] for column in cursor.description],
            )
        return summary, stages
    finally:
        connection.close()

st.title("❄️ SnowTrust")
st.write("GTM performance and data quality, connected to Snowflake.")
st.caption("Independent portfolio project · Synthetic business data")

if st.sidebar.button("Refresh Snowflake data"):
    load_analytics.clear()

st.sidebar.caption(
    "Reads existing analytics tables. Refreshing does not rebuild dbt models."
)

try:
    summary, stages = load_analytics()
except Exception:
    st.error(
        "Could not read the analytics tables. Check your Snowflake "
        "connection with: dbt debug --profiles-dir ."
    )
    st.stop()

if len(summary) != 1:
    st.error("Expected exactly one executive summary row.")
    st.stop()

row = summary.iloc[0]
st.caption(
    f"Demo reporting date: {row['AS_OF_DATE']} · "
    f"Warehouse model built: {row['BUILT_AT']}"
)

overview, quality, definitions = st.tabs([
    "Executive overview", "Data quality", "Metric definitions"
])

with overview:
    columns = st.columns(4)
    columns[0].metric("Monthly recurring revenue", f"${row['MRR_USD']:,.0f}")
    columns[1].metric(
        "Open pipeline ACV", f"${row['OPEN_PIPELINE_ACV_USD']:,.0f}"
    )
    rate = row["CLOSED_OPPORTUNITY_WIN_RATE_PCT"]
    columns[2].metric(
        "Closed-opportunity win rate",
        "N/A" if pd.isna(rate) else f"{rate:.0f}%",
    )
    columns[3].metric(
        "Pending invoices", f"${row['PENDING_INVOICE_USD']:,.0f}"
    )

    st.subheader("Opportunity value by stage")
    stages["ANNUAL_CONTRACT_VALUE_USD"] = (
        stages["ANNUAL_CONTRACT_VALUE_USD"].astype(float)
    )
    figure = px.bar(
        stages,
        x="STAGE",
        y="ANNUAL_CONTRACT_VALUE_USD",
        color="STAGE",
        labels={
            "STAGE": "Stage",
            "ANNUAL_CONTRACT_VALUE_USD": "Annual contract value (USD)",
        },
        category_orders={
            "STAGE": ["Qualified", "Proposal", "Closed Won", "Closed Lost"]
        },
    )
    figure.update_layout(showlegend=False)
    st.plotly_chart(figure, use_container_width=True)

    st.subheader("Executive reporting table")
    st.dataframe(summary, hide_index=True)
    st.download_button(
        "Download executive metrics",
        summary.to_csv(index=False),
        file_name="snowtrust_executive_metrics.csv",
        mime="text/csv",
    )

with quality:
    st.subheader("Latest local dbt execution")
    st.caption(
        "Results come from target/run_results.json. "
        "They describe that execution, not continuous monitoring."
    )
    artifact = ROOT / "target" / "run_results.json"
    if not artifact.exists():
        st.info("Run dbt build --profiles-dir . to generate test results.")
    else:
        result = json.loads(artifact.read_text())
        tests = [
            {
                "test": item["unique_id"].split(".", 2)[-1],
                "status": item["status"],
                "seconds": round(item.get("execution_time", 0), 2),
            }
            for item in result.get("results", [])
            if item["unique_id"].startswith("test.")
        ]
        st.caption(
            f"Artifact generated: "
            f"{result.get('metadata', {}).get('generated_at', 'Unknown')}"
        )
        if tests:
            passed = sum(test["status"] == "pass" for test in tests)
            st.metric("Tests passed in this execution", f"{passed} / {len(tests)}")
            if passed == len(tests):
                st.success("All tests recorded in this execution passed.")
            else:
                st.warning("Some tests did not pass. Inspect the results below.")
            st.dataframe(pd.DataFrame(tests), hide_index=True)
        else:
            st.info("This execution artifact contains no data tests.")

with definitions:
    st.markdown("""
- **MRR:** Monthly subscription value active on the demo reporting date.
- **Annualized MRR:** MRR multiplied by 12; not recognized revenue.
- **Open pipeline ACV:** Annual contract value in Qualified and Proposal stages.
- **Win rate:** Closed Won opportunities divided by all closed opportunities.
- **Pending invoices:** Invoice value marked Pending; not necessarily overdue.
- **Stage chart:** Includes open, won, and lost opportunity values separately.

Opportunity stages and payment statuses are supplied snapshots.
This demo does not reconstruct historical stage or payment changes.
""")

st.caption("Snowflake · SQL · Python · dbt · Streamlit")

# SnowTrust publish status panel
with quality:
    st.divider()
    st.subheader("Latest publish gate result")
    st.caption("Latest local publisher record; not a warehouse audit log.")

    status_path = ROOT / "target" / "publish_status.json"
    if status_path.exists():
        publish = json.loads(status_path.read_text())
        status = publish.get("status", "UNKNOWN")

        if status == "PUBLISHED":
            st.success(publish["message"])
        elif status == "BLOCKED":
            st.error(publish["message"])
        else:
            st.info(status)

        st.write("Source schema:", publish.get("source"))
        st.write("Recorded at (UTC):", publish.get("recorded_at"))
        st.code(publish.get("run_id", ""), language=None)

        results_path = (
            Path(publish["artifact_directory"]) / "run_results.json"
        )
        if results_path.exists():
            execution = json.loads(results_path.read_text())
            checks = [
                {
                    "test": item["unique_id"].split(".", 2)[-1],
                    "status": item["status"],
                }
                for item in execution.get("results", [])
                if item["unique_id"].startswith("test.")
            ]
            if checks:
                st.dataframe(pd.DataFrame(checks), hide_index=True)
    else:
        st.info("No publish result recorded yet.")
