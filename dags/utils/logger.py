import logging
import os
import datetime
from airflow.utils.email import send_email
from dotenv import load_dotenv

load_dotenv()

# Global error buffer and email recipients
error_messages = []
email_recipients = [email.strip() for email in os.getenv("EMAIL_RECIPIENTS", "").split(",") if email]


def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']


def setup_logger(log_file_name: str = "app.log"):
    """
    Sets up a logger that writes to a log file and captures error messages into a global buffer.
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

        # File handler
        file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Inline error handler that adds to buffer
        def emit_error(record):
            if record.levelno >= logging.ERROR:
                msg = formatter.format(record)
                error_messages.append(msg)

        error_handler = logging.Handler()
        error_handler.setLevel(logging.ERROR)
        error_handler.emit = emit_error
        error_handler.setFormatter(formatter)
        logger.addHandler(error_handler)

    return logger

logger = setup_logger()


def send_buffered_errors(subject: str = "Airflow DAG - Error Log", to_emails: list = None):
    logger.error("Sending buffered error messages via email")
    """
    Sends all buffered error messages via email. Can be used as a standalone Airflow task.
    """
    recipients = to_emails or email_recipients
    logger.info(f"Sending error {len(error_messages)} messages to {recipients}")
    if not error_messages:
        return
    if not recipients:
        logger.warning("Cannot send error email: recipient list is empty but error messages exist.")
        return

    html_content = "<p>Error(s) occurred during execution:</p><ul>"
    for msg in error_messages:
        html_content += f"<li>{msg}</li>"
    html_content += "</ul>"

    try:
        send_email(to=recipients, subject=subject, html_content=html_content)
        logging.getLogger("AppLogger").info("Error notification email sent.")
    except Exception as e:
        logging.getLogger("AppLogger").error(f"Failed to send error email: {str(e)}")

    error_messages.clear()
