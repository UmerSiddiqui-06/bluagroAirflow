from airflow.models import DagRun
from airflow.utils.state import State
from airflow.utils.session import provide_session

@provide_session
def get_last_dag_run_successful_date(dag_id, session=None):
    last_successful = (
        session.query(DagRun)
        .filter(
            DagRun.dag_id == dag_id,
            DagRun.state == State.SUCCESS
        )
        .order_by(DagRun.execution_date.desc())
        .first()
    )

    if last_successful:
        return last_successful.execution_date
    else:
        return None   