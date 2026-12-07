
import logging
from pathlib import Path


def setup_logging(log_directory="logs"):
    log_directory = Path(log_directory)
    log_directory.mkdir(parents=True, exist_ok=True)

    log_file = log_directory / "backup_system.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler()
        ],
        force=True
    )

    return logging.getLogger("backup_system")
