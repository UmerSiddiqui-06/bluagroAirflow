import logging
import os
import datetime
import inspect
from airflow.utils.email import send_email


def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file_name: str = "app.log"):
    logger = logging.getLogger("AppLogger")
    logger.setLevel(logging.DEBUG)
    logger.propagate = False  # Prevent duplicate logging

    # Clear existing handlers to avoid duplicates
    if logger.hasHandlers():
        logger.handlers.clear()

    logging_enabled = str_to_bool(os.getenv("LOGGING", "true"))

    if logging_enabled:
        log_file_path = os.path.join('logs', log_file_name)
        os.makedirs(os.path.dirname(log_file_path), exist_ok=True)

        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler = logging.FileHandler(log_file_path, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)

        logger.addHandler(file_handler)

    return logger


logger = setup_logger("app.log")


# Global error buffer and recipient list
error_messages = []
email_recipients = [] # Default recipient

def set_recipients(email_list: list):
    global email_recipients 
    email_recipients = email_list or [] 

def clear_email_recipients():
    global email_recipients
    email_recipients = []

# Add error to internal buffer
def log_error(message: str):
    # Get timestamp
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Get calling file and function
    frame = inspect.stack()[1]
    file_name = os.path.basename(frame.filename)
    function_name = frame.function

    # Format the message
    formatted_message = f"[{timestamp}] ({file_name}:{function_name}) {message}"

    error_messages.append(formatted_message)

# Send all buffered errors in a single email
def flush_error_email(subject: str = "Airflow DAG - Error Log", to_emails: list = None):
    recipients = to_emails if to_emails is not None else email_recipients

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
        logger.info("Error notification email sent.")
    except Exception as e:
        logger.error(f"Failed to send error email: {str(e)}")

    error_messages.clear()