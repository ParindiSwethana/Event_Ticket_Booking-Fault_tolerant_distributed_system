import logging
from datetime import datetime, timezone
from typing import Optional


def get_cluster_logger(node_id: str) -> logging.Logger:
    logger = logging.getLogger(f"cluster.{node_id}")
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def log_ordered_event(
    logger: logging.Logger,
    node_id: str,
    action: str,
    lamport_ts: int,
    synced_ts: float,
    raw_ts: Optional[float] = None,
    details: str = "",
) -> None:
    """Logs an event with both logical (Lamport) and physical (synced vs raw) timestamps."""
    synced_iso = datetime.fromtimestamp(synced_ts, tz=timezone.utc).strftime("%H:%M:%S.%f")[:-3]
    raw_part = ""
    if raw_ts is not None:
        raw_iso = datetime.fromtimestamp(raw_ts, tz=timezone.utc).strftime("%H:%M:%S.%f")[:-3]
        raw_part = f" | raw={raw_iso}"

    logger.info(
        f"[{node_id}] {action} | lamport={lamport_ts} | synced={synced_iso}{raw_part} | {details}"
    )