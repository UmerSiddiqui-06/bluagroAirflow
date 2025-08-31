import logging
from airflow.configuration import conf
from airflow.utils.email import send_email
from airflow.operators.python import get_current_context
from typing import List, Dict, Any
import threading
import os

# Global storage for tracking filename lengths
filename_lengths = {}
max_filename_length = 0
length_lock = threading.Lock()

# Uses AIRFLOW__EMAIL__EMAIL_RECIPIENTS environment variable
email_recipients = [email.strip() for email in conf.get("email", "EMAIL_RECIPIENTS", fallback="").split(",") if email.strip()]

# Global in-memory storage for alerts
alert_buffer = []
alert_lock = threading.Lock()

class PaddingFormatter(logging.Formatter):
    def __init__(self):
        super().__init__()
        self.max_filename_length = 0
        
    def update_max_length(self, filename, line_no):
        """Update the maximum filename length needed for padding"""
        # Combine filename and line number for the full context
        file_context = f"{filename}:{line_no}"
        with length_lock:
            if len(file_context) > self.max_filename_length:
                self.max_filename_length = len(file_context)
            # Also store individual for quick lookup
            filename_lengths[filename] = len(file_context)
            
    def format(self, record):
        # Extract filename and line number
        filename = os.path.basename(record.pathname)
        line_no = record.lineno
        file_context = f"{filename}:{line_no}"
        
        # Update max length if needed
        if len(file_context) > self.max_filename_length:
            self.update_max_length(filename, line_no)
        
        # Pad the file context to align all entries
        padded_file_context = file_context.ljust(self.max_filename_length)
        
        # Format the message with padded file context
        return f"{self.formatTime(record)} | {record.levelname:8} | {{{padded_file_context}}} | {record.getMessage()}"

def setup_logger():
    logger = logging.getLogger("AppLogger")
    logger.setLevel(logging.DEBUG)

    if logger.hasHandlers():
        logger.handlers.clear()

    # Use our custom formatter with padding
    formatter = PaddingFormatter()

    # --- Console / stdout handler ---
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # --- Alert handler (captures WARNING/ERROR into buffer) ---
    # For alerts, we'll use a simpler format without file context
    alert_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s"
    )
    
    def emit_alert(record):
        if record.levelno >= logging.WARNING:
            msg = alert_formatter.format(record)
            with alert_lock:
                alert_buffer.append({
                    'message': msg,
                    'level': record.levelname,
                    'timestamp': record.created
                })

    alert_handler = logging.Handler()
    alert_handler.setLevel(logging.WARNING)
    alert_handler.emit = emit_alert
    logger.addHandler(alert_handler)

    return logger

logger = setup_logger()

def send_buffered_alerts(**kwargs):
    to_emails = kwargs.get("to_emails")   # optional override from task call
    subject = kwargs.get("subject") 
    recipients = to_emails or email_recipients
    if not recipients:
        logger.warning("Cannot send alert email: recipient list is empty.")
        return

    # Get alerts from buffer (thread-safe)
    with alert_lock:
        current_alerts = alert_buffer.copy()
        alert_buffer.clear()  # Clear the buffer after copying

    if not current_alerts:
        logger.info("No alerts in buffer. Nothing to send.")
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

    # Sort alerts by timestamp (chronological order)
    current_alerts.sort(key=lambda x: x['timestamp'])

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

    for alert in current_alerts:
        entry = alert['message']
        if not entry.strip():
            continue
        if alert['level'] == 'ERROR':
            html_content += f'<li style="color: red;"><pre>{entry.strip()}</pre></li><hr>'
        elif alert['level'] == 'WARNING':
            html_content += f'<li style="color: orange;"><pre>{entry.strip()}</pre></li><hr>'
        else:
            html_content += f'<li><pre>{entry.strip()}</pre></li><hr>'

    html_content += "</ul>"

    try:
        send_email(to=recipients, subject=email_subject, html_content=html_content)
    except Exception as e:
        logger.error(f"Failed to send alert email: {e}", exc_info=True)
        # If email fails, put alerts back in buffer for next attempt
        with alert_lock:
            alert_buffer.extend(current_alerts)