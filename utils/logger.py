import logging
import os
import sys
import io

def str_to_bool(val):
    return str(val).lower() in ['true', '1', 'yes']

def setup_logger(log_file='logs/magento_api_client.log'):
    logger = logging.getLogger("APIClientWrapper")
    logger.setLevel(logging.DEBUG)

    if logger.hasHandlers():
        logger.handlers.clear()

    formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')

    logging_enabled = str_to_bool(os.getenv("LOGGING", "false"))
    console_enabled = str_to_bool(os.getenv("CONSOLELOGGING", "false"))

    if logging_enabled:
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        if console_enabled:
            sys.stdout = io.TextIOWrapper(sys.stdout.detach(), encoding='utf-8')
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(logging.INFO)
            console_handler.setFormatter(formatter)
            logger.addHandler(console_handler)

    return logger
