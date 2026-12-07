import logging
import os
import logging.config
from logging.handlers import SocketHandler
import pythonjsonlogger.jsonlogger
from src import logcolor

log_dir = os.path.join('src', 'logs')
if not os.path.exists(log_dir):
    os.makedirs(log_dir, exist_ok=True)
logging.config.fileConfig(os.path.join('src', 'logging.ini'), disable_existing_loggers=True)
log = logging.getLogger(__name__)
try:
    socket_handler = SocketHandler("127.0.0.1", 19996)
except:
    pass
log.addHandler(socket_handler)
