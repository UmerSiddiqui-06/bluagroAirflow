import os
from datetime import datetime
from app.utils.logger import logger
from airflow.models import DagRun
from airflow.utils.state import State
from airflow.utils.session import provide_session

@provide_session
def get_last_dag_run_successful_date(dag_id, session=None):
    return (
        session.query(DagRun)
        .filter(
            DagRun.dag_id == dag_id,
            DagRun.state == State.SUCCESS
        )
        .order_by(DagRun.execution_date.desc())
        .first()
    )     
def store_successful_run_time(execution_date=None, **kwargs):
    if execution_date is None:
        execution_date = datetime.utcnow()
        
    dag_id = kwargs['dag'].dag_id
    
    last_run_file = f"/tmp/last_run_{dag_id}.txt"
    with open(last_run_file, 'w') as f:
        f.write(execution_date.isoformat())
    logger.info(f"Stored successful run time for DAG {dag_id}: {execution_date.isoformat()}")