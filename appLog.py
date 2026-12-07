import io
import logging
import logging.config
import os
from logging.handlers import SocketHandler
import pythonjsonlogger.jsonlogger  # noqa: F401 - referenced by logging.ini
from src import logcolor  # noqa: F401 - referenced by logging.ini
from src.app_paths import get_logs_dir, get_resource_path

log_dir = get_logs_dir()
log_file = os.path.join(log_dir, "app.log").replace("\\", "/")
ini_path = get_resource_path("src", "logging.ini")

if os.path.isfile(ini_path):
    try:
        with open(ini_path, "r", encoding="utf-8") as f:
            ini_text = f.read().replace("./src/logs/app.log", log_file)
        logging.config.fileConfig(io.StringIO(ini_text), disable_existing_loggers=True)
    except Exception:
        logging.basicConfig(
            level=logging.INFO,
            handlers=[logging.FileHandler(log_file, encoding="utf-8"), logging.StreamHandler()],
        )
else:
    logging.basicConfig(
        level=logging.INFO,
        handlers=[logging.FileHandler(log_file, encoding="utf-8"), logging.StreamHandler()],
    )

log = logging.getLogger(__name__)
try:
    socket_handler = SocketHandler("127.0.0.1", 19996)
    log.addHandler(socket_handler)
except Exception:
    pass
