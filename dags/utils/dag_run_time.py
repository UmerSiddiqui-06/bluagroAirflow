import os
from datetime import datetime
from utils.logger import logger
def get_last_dag_run_successful_date(dag_id):
    last_run_file = f"/tmp/last_run_{dag_id}.txt"
    if os.path.exists(last_run_file):
        with open(last_run_file, 'r') as f:
            last_run_str = f.read().strip()
            if last_run_str:
                logger.info(f"Last successful run time for DAG {dag_id}: {last_run_str}")
                return datetime.fromisoformat(last_run_str)
    return None
        
def store_successful_run_time(execution_date=None, **kwargs):
    if execution_date is None:
        execution_date = datetime.utcnow()
        
    dag_id = kwargs['dag'].dag_id
    
    last_run_file = f"/tmp/last_run_{dag_id}.txt"
    with open(last_run_file, 'w') as f:
        f.write(execution_date.isoformat())
    logger.info(f"Stored successful run time for DAG {dag_id}: {execution_date.isoformat()}")