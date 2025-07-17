import logging
import os
import sys
import io

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file=None):
    logger = logging.getLogger("AppLogger")
    logger.setLevel(logging.DEBUG)

    # Clear existing handlers if any
    if logger.hasHandlers():
        logger.handlers.clear()

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    logging_enabled = str_to_bool(os.getenv("LOGGING", "true"))
    console_enabled = str_to_bool(os.getenv("CONSOLELOGGING", "true"))

    if logging_enabled:
        # Default log file (always logs/log.log)
        default_log_file = 'logs/full_log.log'
        os.makedirs(os.path.dirname(default_log_file), exist_ok=True)
        
        # Add handler for default log file
        default_file_handler = logging.FileHandler(default_log_file, encoding='utf-8')
        default_file_handler.setLevel(logging.DEBUG)
        default_file_handler.setFormatter(formatter)
        logger.addHandler(default_file_handler)

        # If a custom log file is provided, ensure it's inside logs/ folder
        if log_file:
            # Force the log file to be inside logs/ directory
            custom_log_file = os.path.join('logs', os.path.basename(log_file))
            os.makedirs(os.path.dirname(custom_log_file), exist_ok=True)
            
            custom_file_handler = logging.FileHandler(custom_log_file, encoding='utf-8')
            custom_file_handler.setLevel(logging.DEBUG)
            custom_file_handler.setFormatter(formatter)
            logger.addHandler(custom_file_handler)

        if console_enabled:
            sys.stdout = io.TextIOWrapper(sys.stdout.detach(), encoding='utf-8')
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

    return logger