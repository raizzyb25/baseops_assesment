import json
import logging

from etl.pipeline import run_etl

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """
    Configure root logging once so downstream modules can emit structured progress messages.
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def main() -> None:
    configure_logging()
    logger.info("Starting Base Operations ETL pipeline (CCC 2021)...")
    stats = run_etl()
    logger.info("ETL completed. Run statistics:\n%s", json.dumps(stats, indent=2, default=str))


if __name__ == "__main__":
    main()
