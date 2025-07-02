"""
Centralized logging configuration for the entire project.
This module provides a consistent logging setup with rotation and different log levels.
"""

import os
import logging
from logging.handlers import RotatingFileHandler
import sys

# Create logs directory if it doesn't exist
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
os.makedirs(LOG_DIR, exist_ok=True)

# Log file paths
APP_LOG_FILE = os.path.join(LOG_DIR, 'app.log')
ERROR_LOG_FILE = os.path.join(LOG_DIR, 'error.log')
DEBUG_LOG_FILE = os.path.join(LOG_DIR, 'debug.log')

# Maximum log file size (10 MB)
MAX_LOG_SIZE = 10 * 1024 * 1024
# Number of backup files to keep
BACKUP_COUNT = 5

# Cache created file handlers to avoid duplicating handlers pointing to the same file. This prevents
# multiple open file descriptors that can cause issues on Windows when RotatingFileHandler attempts
# to rotate (rename) the log file.
_FILE_HANDLERS: dict[str, RotatingFileHandler] = {}

def setup_logger(name, log_file=None, level=logging.INFO):
    """
    Set up a logger with specified name, log file, and level.
    
    Args:
        name (str): Logger name
        log_file (str, optional): Path to log file. If None, logs to console only.
        level (int, optional): Logging level. Defaults to INFO.
        
    Returns:
        logging.Logger: Configured logger
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Remove existing handlers to avoid duplicates when reloading
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    )
    
    # Add console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Add (or reuse) file handler if log_file is specified
    if log_file:
        # Re-use an existing handler for the same log file if we have already created one.
        # This ensures that only one RotatingFileHandler instance keeps the file handle open,
        # avoiding `PermissionError: [WinError 32]` during rollover on Windows.
        file_handler = _FILE_HANDLERS.get(log_file)

        if file_handler is None:
            file_handler = RotatingFileHandler(
                log_file,
                maxBytes=MAX_LOG_SIZE,
                backupCount=BACKUP_COUNT,
                delay=True,  # defer opening the file until the first emit
            )
            file_handler.setFormatter(formatter)
            _FILE_HANDLERS[log_file] = file_handler

        # Only add the handler if it's not already present on this logger
        if file_handler not in logger.handlers:
            logger.addHandler(file_handler)
    
    return logger

# Create default loggers
app_logger = setup_logger('app', APP_LOG_FILE, logging.INFO)
error_logger = setup_logger('error', ERROR_LOG_FILE, logging.ERROR)
debug_logger = setup_logger('debug', DEBUG_LOG_FILE, logging.DEBUG)

def get_logger(name, log_level=logging.INFO):
    """
    Get a logger with the specified name and level.
    This will create a module-specific logger that logs to both console and the appropriate log file.
    
    Args:
        name (str): Logger name (typically __name__ from the calling module)
        log_level (int, optional): Logging level. Defaults to INFO.
        
    Returns:
        logging.Logger: Configured logger
    """
    # Determine appropriate log file based on level
    if log_level <= logging.DEBUG:
        log_file = DEBUG_LOG_FILE
    elif log_level >= logging.ERROR:
        log_file = ERROR_LOG_FILE
    else:
        log_file = APP_LOG_FILE
        
    return setup_logger(name, log_file, log_level)
