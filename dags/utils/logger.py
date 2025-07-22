import logging
import os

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