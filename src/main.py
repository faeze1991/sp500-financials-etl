"""
main.py
-------
Orchestrates the full pipeline: extract -> transform -> load.
Run with: python src/main.py
"""

from extract import extract_all, load_config
from transform import transform_all
from load import load_all
from logger import get_logger

logger = get_logger(__name__)


def main():
    cfg = load_config()
    logger.info("=== Starting extraction ===")
    extract_all(cfg)

    logger.info("=== Starting transform ===")
    df = transform_all(cfg)

    logger.info("=== Starting load ===")
    load_all(df, cfg)

    logger.info("=== Pipeline complete ===")
    return df


if __name__ == "__main__":
    main()
