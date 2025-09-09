import os
from airflow.models import DagRun
from airflow.utils.state import State
from airflow.utils.session import provide_session
from datetime import datetime

@provide_session
def get_last_dag_run_successful_date(dag_id, session=None):
    # Check environment variable first
    env_value = os.getenv("LAST_DAG_RUN_TIME")
    if env_value:
        try:
            # Try parsing into datetime
            return datetime.fromisoformat(env_value)
        except ValueError:
            # If parsing fails, just return raw string
            return env_value

    # Otherwise, fetch from Airflow DB
    last_successful = (
        session.query(DagRun)
        .filter(
            DagRun.dag_id == dag_id,
            DagRun.state == State.SUCCESS
        )
        .order_by(DagRun.execution_date.desc())
        .first()
    )

    return last_successful.execution_date if last_successful else None