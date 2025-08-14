import logging
import os
from airflow.utils.email import send_email
from dotenv import load_dotenv

load_dotenv()

email_recipients = [email.strip() for email in os.getenv("EMAIL_RECIPIENTS", "").split(",") if email]

# Combined log file for both warnings and errors
ALERT_FILE = "/tmp/alert_logs"

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file_name: str = "app.log"):
    logger = logging.getLogger("AppLogger")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    if logger.hasHandlers():
        logger.handlers.clear()

    logging_enabled = str_to_bool(os.getenv("LOGGING", "true"))
    if logging_enabled:
        log_file_path = os.path.join('logs', log_file_name)
        os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

        # File handler for normal logging
        file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Ensure alert log directory exists
        os.makedirs(os.path.dirname(ALERT_FILE), exist_ok=True)

        # Alert handler appends warnings and errors to /tmp/alert_logs
        def emit_alert(record):
            if record.levelno >= logging.WARNING:
                msg = formatter.format(record)
                with open(ALERT_FILE, 'a', encoding='utf-8') as af:
                    af.write(msg + "\n")

        alert_handler = logging.Handler()
        alert_handler.setLevel(logging.WARNING)
        alert_handler.emit = emit_alert
        alert_handler.setFormatter(formatter)
        logger.addHandler(alert_handler)

    return logger

logger = setup_logger()

def send_buffered_alerts(subject: str = "Airflow DAG - Alert Log", to_emails: list = None):
    recipients = to_emails or email_recipients
    if not recipients:
        logger.warning("Cannot send alert email: recipient list is empty.")
        return

    if not os.path.exists(ALERT_FILE):
        logger.info(f"No alert log file found at {ALERT_FILE}. Nothing to send.")
        return

    try:
        with open(ALERT_FILE, 'r', encoding='utf-8') as af:
            alerts = af.readlines()
    except Exception as e:
        logger.error(f"Failed to read alert log file: {e}", exc_info=True)
        return

    if not alerts:
        logger.info("Alert log file is empty. Nothing to send.")
        try:
            os.remove(ALERT_FILE)
        except Exception:
            pass
        return

    # Create HTML content maintaining original order
    html_content = "<h3>Alerts occurred during execution (in chronological order):</h3><ul>"
    for msg in alerts:
        # Color code based on level but maintain order
        if " - ERROR - " in msg:
            html_content += f'<li style="color: red;">{msg.strip()}</li>'
        elif " - WARNING - " in msg:
            html_content += f'<li style="color: orange;">{msg.strip()}</li>'
        else:
            html_content += f'<li>{msg.strip()}</li>'
    html_content += "</ul>"

    try:
        send_email(to=recipients, subject=subject, html_content=html_content)
        logger.info(f"Alert email sent successfully to {recipients}")
        os.remove(ALERT_FILE)
    except Exception as e:
        logger.error(f"Failed to send alert email: {e}", exc_info=True)