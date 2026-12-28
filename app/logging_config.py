import logging
from logging.handlers import RotatingFileHandler

from app.config import BASE_DIR

LOG_FILE = BASE_DIR / "app.log"


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            RotatingFileHandler(LOG_FILE, maxBytes=1_000_000, backupCount=1, encoding="utf-8", delay=True),
            logging.StreamHandler(),
        ],
    )
