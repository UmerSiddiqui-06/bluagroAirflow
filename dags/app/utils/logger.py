import logging
import os
from airflow.utils.email import send_email
from dotenv import load_dotenv
from airflow.models import DagRun
from airflow.operators.python import get_current_context

load_dotenv()

email_recipients = [email.strip() for email in os.getenv("EMAIL_RECIPIENTS", "").split(",") if email]

# Combined log file for both warnings and errors
AIRFLOW_HOME = os.getenv("AIRFLOW_HOME", os.path.expanduser("~/airflow"))
ALERT_FILE = os.path.join(AIRFLOW_HOME, "logs", "alert_logs")
os.makedirs(os.path.dirname(ALERT_FILE), exist_ok=True)

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file_name: str = "app.log"):
    logger = logging.getLogger("AppLogger")
    logger.setLevel(logging.DEBUG)

    if logger.hasHandlers():
        logger.handlers.clear()

    logging_enabled = str_to_bool(os.getenv("LOGGING", "true"))
    local_logging = str_to_bool(os.getenv("LOCAL_LOGGING", "true"))
    
    if not logging_enabled:
        # If LOGGING is false, return a logger with no handlers (no logging at all)
        return logger
    
    # If we reach here, LOGGING is true
    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    # File handler for normal logging (only if LOCAL_LOGGING is True)
    if local_logging:
        log_file_path = os.path.join('logs', log_file_name)
        os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

        file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    # Alert handler for warnings and errors (always set up when LOGGING is true)
    os.makedirs(os.path.dirname(ALERT_FILE), exist_ok=True)

    def emit_alert(record):
        if record.levelno >= logging.WARNING:
            # format() already includes traceback if exc_info=True
            msg = formatter.format(record)

            # Write whole record (message + traceback) as ONE block
            with open(ALERT_FILE, 'a', encoding='utf-8') as af:
                af.write(msg)
                af.write("\n\n")  # separator only once per record

    alert_handler = logging.Handler()
    alert_handler.setLevel(logging.WARNING)
    alert_handler.emit = emit_alert
    alert_handler.setFormatter(formatter)
    logger.addHandler(alert_handler)

    return logger

logger = setup_logger()

def send_buffered_alerts(subject: str = None, to_emails: list = None):
    recipients = to_emails or email_recipients
    if not recipients:
        logger.warning("Cannot send alert email: recipient list is empty.")
        return

    if not os.path.exists(ALERT_FILE):
        logger.info(f"No alert log file found at {ALERT_FILE}. Nothing to send.")
        return

    try:
        with open(ALERT_FILE, 'r', encoding='utf-8') as af:
            content = af.read().strip()
            entries = content.split("\n\n")  # split into blocks
    except Exception as e:
        logger.error(f"Failed to read alert log file: {e}", exc_info=True)
        return

    # Get DAG context information
    try:
        context = get_current_context()
        dag_id = context['dag'].dag_id
        dag_description = context['dag'].description
        execution_date = context['execution_date']
        task_id = context['task'].task_id
    except Exception as e:
        logger.warning(f"Could not get DAG context: {e}")
        dag_id = "Unknown DAG"
        dag_description = "No description available"
        execution_date = "Unknown execution time"
        task_id = "Unknown task"

    # Use custom subject if provided, otherwise generate one
    email_subject = subject or f"Airflow Alert - {dag_id} - {execution_date}"

    if not content:
        logger.info("Alert log file is empty. Nothing to send.")
        try:
            os.remove(ALERT_FILE)
        except Exception:
            pass
        return

    # Create HTML content with DAG info and alerts
    html_content = f"""
    <h2>DAG Execution Details</h2>
    <table border="1" cellpadding="5" cellspacing="0">
        <tr><th>DAG ID</th><td>{dag_id}</td></tr>
        <tr><th>Description</th><td>{dag_description or 'No description'}</td></tr>
        <tr><th>Execution Time</th><td>{execution_date}</td></tr>
        <tr><th>Task ID</th><td>{task_id}</td></tr>
    </table>
    
    <h2>Alerts (in chronological order):</h2>
    <ul>
    """

    for entry in entries:
        if not entry.strip():
            continue
        if " - ERROR - " in entry:
            html_content += f'<li style="color: red;"><pre>{entry.strip()}</pre></li><hr>'
        elif " - WARNING - " in entry:
            html_content += f'<li style="color: orange;"><pre>{entry.strip()}</pre></li><hr>'
        else:
            html_content += f'<li><pre>{entry.strip()}</pre></li><hr>'

    html_content += "</ul>"

    try:
        send_email(to=recipients, subject=email_subject, html_content=html_content)
        logger.info(f"Alert email sent successfully to {recipients}")
        os.remove(ALERT_FILE)
    except Exception as e:
        logger.error(f"Failed to send alert email: {e}", exc_info=True)