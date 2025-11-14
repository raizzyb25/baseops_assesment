from typing import Optional

import geopandas as gpd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from .config import config


def get_engine() -> Engine:
    """
    Create a SQLAlchemy engine from DATABASE_URL config.

    Expects Postgres/PostGIS URL, e.g.:
      postgresql+psycopg2://user:password@localhost:5432/base_ops
    """
    engine = create_engine(config.db.url)
    return engine


def ensure_events_table(engine: Engine) -> None:
    """
    Create the events table in Postgres/PostGIS if it doesn't already exist.

    NOTE:
    - This uses a simple DDL statement.
    - In real life, you might manage schema with Alembic / migrations.
    """
    ddl = """
    CREATE TABLE IF NOT EXISTS events (
        event_id SMALLINT,
        event_date DATE,
        event_state TEXT,
        event_county TEXT,
        event_city TEXT,
        event_type TEXT,
        event_source TEXT,
        geometry geometry(Point, 4326)
    );
    """

    # IDEA: In a more robust system, we might:
    #  - Add primary keys and indexes
    #  - Enforce NOT NULL constraints where appropriate
    #  - Add spatial index on geometry

    with engine.begin() as conn:
        conn.execute(text(ddl))


def load_events_to_db(gdf: gpd.GeoDataFrame, engine: Optional[Engine] = None) -> int:
    """
    Append events GeoDataFrame to the database using GeoPandas' to_postgis.

    Returns:
        Number of rows inserted.
    """
    if engine is None:
        engine = get_engine()

    ensure_events_table(engine)

    # Use GeoPandas helper. Requires PostGIS and geoalchemy2.
    gdf.to_postgis(
        name=config.db.events_table,
        con=engine,
        if_exists="append",
        index=False,
    )

    return len(gdf)
