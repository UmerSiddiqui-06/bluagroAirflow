
def get_last_dag_run_successful_date(dag_id):
    last_run_file = f"/tmp/last_run_{dag_id}.txt"
    if os.path.exists(last_run_file):
        with open(last_run_file, 'r') as f:
            last_run_str = f.read().strip()
            if last_run_str:
                return datetime.fromisoformat(last_run_str)
    return None
    

def store_last_run_time(dag_id, execution_date):
    last_run_file = f"/tmp/last_run_{dag_id}.txt"
    with open(last_run_file, 'w') as f:
        f.write(execution_date.isoformat())
        
def store_successful_run_time(execution_date=None, **kwargs):
    if execution_date is None:
        execution_date = datetime.utcnow()
        
    dag_id = kwargs['dag'].dag_id
    
    store_last_run_time(dag_id, execution_date)