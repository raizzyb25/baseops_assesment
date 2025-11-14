import logging
from typing import Dict, Any

from .data_sources import load_all_sources
from .transformations import transform_ccc_data
from .db import get_engine, load_events_to_db

logger = logging.getLogger(__name__)


def run_etl() -> Dict[str, Any]:
    """
    High-level orchestration of the ETL pipeline:

      1. Load existing events (GeoJSON) – representing current DB
      2. Fetch CCC data from Dataverse (streaming)
      3. Load county polygons
      4. Transform CCC data (clean, spatial join, dedupe)
      5. Load new events into Postgres/PostGIS

    Returns:
        Dictionary with basic run statistics (for logging/monitoring).
    """
    logger.info("Loading baseline events, CCC feed, and county polygons...")
    existing_gdf, raw_ccc_df, county_gdf = load_all_sources()
    logger.info(
        "Loaded %s existing events, %s CCC rows, %s counties",
        len(existing_gdf),
        len(raw_ccc_df),
        len(county_gdf),
    )

    logger.info("Transforming CCC data (clean -> spatial join -> dedupe)...")
    deduped_gdf, enriched_gdf = transform_ccc_data(
        raw_ccc_df=raw_ccc_df,
        county_gdf=county_gdf,
        existing_gdf=existing_gdf,
    )
    logger.info(
        "Transformation complete: %s enriched rows | %s new rows after dedupe",
        len(enriched_gdf),
        len(deduped_gdf),
    )

    logger.info("Creating database engine and loading new events...")
    engine = get_engine()
    inserted_rows = load_events_to_db(deduped_gdf, engine=engine)
    logger.info("Database load finished. Inserted %s rows.", inserted_rows)

    run_stats = {
        "existing_events": len(existing_gdf),
        "raw_ccc_rows": len(raw_ccc_df),
        "enriched_rows": len(enriched_gdf),
        "new_events_to_insert": len(deduped_gdf),
        "rows_inserted": inserted_rows,
    }

    # IDEA: Here we could:
    #   - Log run_stats to a logging system (e.g., CloudWatch, ELK, Datadog)
    #   - Emit metrics to a monitoring system (e.g., Prometheus)
    #   - Send notifications/alerts when zero new rows are inserted or when errors occur.

    return run_stats
