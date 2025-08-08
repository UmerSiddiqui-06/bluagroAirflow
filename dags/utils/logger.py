import logging
import os
import datetime
from airflow.utils.email import send_email
from dotenv import load_dotenv

load_dotenv()

email_recipients = [email.strip() for email in os.getenv("EMAIL_RECIPIENTS", "").split(",") if email]

# Directory and filename for error buffer file with timestamp
ERROR_DIR = "/tmp"
ERROR_FILE = os.path.join(ERROR_DIR, f"airflow_error_buffer_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file_name: str = "app.log"):
    """
    Sets up a logger that writes to a log file and appends error messages to a file in /tmp.
    Returns the configured logger.
    """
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

        # File handler for main log file
        file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Ensure error directory exists
        os.makedirs(ERROR_DIR, exist_ok=True)

        # Inline error handler that writes errors to error buffer file in /tmp
        def emit_error(record):
            if record.levelno >= logging.ERROR:
                msg = formatter.format(record)
                # Append error to the error file
                with open(ERROR_FILE, 'a', encoding='utf-8') as ef:
                    ef.write(msg + "\n")

        error_handler = logging.Handler()
        error_handler.setLevel(logging.ERROR)
        error_handler.emit = emit_error
        error_handler.setFormatter(formatter)
        logger.addHandler(error_handler)

    return logger

logger = setup_logger()


def send_buffered_errors(subject: str = "Airflow DAG - Error Log", to_emails: list = None):
    """
    Reads the error buffer file in /tmp, sends all buffered error messages via email,
    then deletes the error buffer file.
    """
    recipients = to_emails or email_recipients
    if not recipients:
        logger.warning("Cannot send error email: recipient list is empty.")
        return

    if not os.path.exists(ERROR_FILE):
        logger.info(f"No error file found at {ERROR_FILE}. Nothing to send.")
        return

    try:
        with open(ERROR_FILE, 'r', encoding='utf-8') as ef:
            errors = ef.readlines()
    except Exception as e:
        logger.error(f"Failed to read error buffer file: {e}", exc_info=True)
        return

    if not errors:
        logger.info("Error buffer file is empty. Nothing to send.")
        try:
            os.remove(ERROR_FILE)
        except Exception:
            pass
        return

    html_content = "<p>Error(s) occurred during execution:</p><ul>"
    for msg in errors:
        html_content += f"<li>{msg.strip()}</li>"
    html_content += "</ul>"

    try:
        send_email(to=recipients, subject=subject, html_content=html_content)
        logger.info(f"Error email sent successfully to {recipients}")
        os.remove(ERROR_FILE)
    except Exception as e:
        logger.error(f"Failed to send error email: {e}", exc_info=True)
