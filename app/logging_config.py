
import json
import logging
import threading
from collections import deque
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler


class StructuredFormatter(logging.Formatter):
    """Formats log records as valid JSON."""

    def format(self, record):
        entry = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": getattr(record, "event", "log"),
            "message": record.getMessage()
        }

        details = getattr(record, "details", None)

        if isinstance(details, dict):
            entry["details"] = details

        if record.exc_info:
            entry["exception"] = self.formatException(
                record.exc_info
            )

        return json.dumps(
            entry,
            ensure_ascii=False,
            default=str
        )


class LogStore(logging.Handler):
    """Thread-safe log history, filtering and error statistics."""

    def __init__(self, max_entries=2000):
        super().__init__()

        self.entries = deque(maxlen=max_entries)
        self.lock = threading.RLock()
        self.total_errors = 0
        self.total_warnings = 0

        self.formatter = logging.Formatter()

    def emit(self, record):
        try:
            entry = {
                "timestamp": datetime.fromtimestamp(
                    record.created,
                    timezone.utc
                ).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "event": getattr(record, "event", "log"),
                "message": record.getMessage(),
                "details": getattr(record, "details", {})
            }

            if record.exc_info:
                entry["exception"] = (
                    self.formatter.formatException(
                        record.exc_info
                    )
                )

            with self.lock:
                self.entries.append(entry)

                if record.levelno >= logging.ERROR:
                    self.total_errors += 1

                elif record.levelno >= logging.WARNING:
                    self.total_warnings += 1

        except Exception:
            self.handleError(record)

    def search(
        self,
        level=None,
        event=None,
        keyword=None,
        limit=100
    ):
        limit = max(1, min(int(limit), 500))

        with self.lock:
            entries = list(self.entries)

        results = []

        for entry in reversed(entries):

            if level and entry["level"] != level.upper():
                continue

            if (
                event
                and event.lower() not in entry["event"].lower()
            ):
                continue

            searchable = (
                entry["message"] + " " +
                entry["event"] + " " +
                json.dumps(
                    entry.get("details", {}),
                    default=str
                )
            ).lower()

            if (
                keyword
                and keyword.lower() not in searchable
            ):
                continue

            results.append(entry)

            if len(results) >= limit:
                break

        return results

    def stats(self):
        with self.lock:
            entries = list(self.entries)

            total_errors = self.total_errors
            total_warnings = self.total_warnings

        levels = {}

        for entry in entries:
            level = entry["level"]

            levels[level] = levels.get(level, 0) + 1

        return {
            "stored_entries": len(entries),
            "max_entries": self.entries.maxlen,
            "total_errors": total_errors,
            "total_warnings": total_warnings,
            "levels": levels,
            "recent_errors": [
                entry
                for entry in reversed(entries)
                if entry["level"] == "ERROR"
            ][:10]
        }


def configure_logging(path):
    logger = logging.getLogger("networklab")

    logger.setLevel(logging.INFO)
    logger.propagate = False

    # Prevent duplicate handlers on repeated configuration.
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()

    file_handler = RotatingFileHandler(
        path,
        maxBytes=2_000_000,
        backupCount=5,
        encoding="utf-8"
    )

    file_handler.setFormatter(
        StructuredFormatter()
    )

    console = logging.StreamHandler()

    console.setFormatter(
        logging.Formatter(
            "%(asctime)s %(levelname)s %(message)s"
        )
    )

    store = LogStore(max_entries=2000)

    logger.addHandler(file_handler)
    logger.addHandler(console)
    logger.addHandler(store)

    logger.log_store = store

    return logger
