from datetime import datetime
from typing import Tuple

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

from .config import config


def filter_year(df: pd.DataFrame, year: int) -> pd.DataFrame:
    """
    Keep only events from the specified year, based on the 'event_date' column.

    If the raw dataset uses a different date column (e.g. 'date'), update
    the column name in the 'date_col' variable.
    """
    # Adjust this if the CCC file uses a different date column name
    date_col = "event_date"
    if date_col not in df.columns:
        # Try a fallback column name
        if "date" in df.columns:
            date_col = "date"
        else:
            raise KeyError(
                "Could not find 'event_date' or 'date' column in CCC dataset. "
                "Please adjust column mappings in filter_year()."
            )

    # Parse to datetime
    df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    # IDEA: Data quality check – log / isolate rows where parsing failed
    # bad_dates = df[df[date_col].isna()]
    # Save or inspect bad_dates in a data lake / QA table.

    df = df[df[date_col].dt.year == year].copy()

    return df


def normalize_ccc_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize the CCC dataframe column names and structure to match the target schema.

    Target schema (Postgres types):
        event_id SMALLINT
        event_date DATE
        event_state TEXT
        event_county TEXT
        event_city TEXT
        event_type TEXT
        event_source TEXT
        geometry GEOMETRY(Point, 4326)

    NOTE:
    - This function assumes the presence of certain logical fields in the CCC data.
      If the dataset uses different names, update the mapping below.
    """
    # Lowercase all columns for easier matching
    df = df.copy()
    df.columns = df.columns.str.lower()

    # Column mapping – adjust based on actual CCC dataset headers
    col_map = {
        "event_id": "event_id",
        "event_date": "event_date",
        "state": "event_state",
        "stateabbr": "event_state",  # alternative example
        "event_state": "event_state",
        "city": "event_city",
        "event_city": "event_city",
        "event_type": "event_type",
        "source": "event_source",
        "event_source": "event_source",
        "latitude": "latitude",
        "longitude": "longitude",
        "lat": "latitude",
        "lon": "longitude",
    }

    standard_cols = {
        "event_id": None,
        "event_date": None,
        "event_state": None,
        "event_city": None,
        "event_type": None,
        "event_source": None,
        "latitude": None,
        "longitude": None,
    }

    # Build standardized dataframe
    std = pd.DataFrame(index=df.index)

    for raw_col, target_col in col_map.items():
        if raw_col in df.columns and target_col in standard_cols:
            std[target_col] = df[raw_col]

    # Basic sanity: ensure required fields exist
    required_fields = [
        "event_date",
        "event_state",
        "event_city",
        "event_type",
        "latitude",
        "longitude",
    ]
    missing = [f for f in required_fields if f not in std.columns]
    if missing:
        raise KeyError(
            f"Missing required fields in CCC data after normalization: {missing}. "
            "Please update col_map in normalize_ccc_columns()."
        )

    # If event_id is missing, we can auto-generate one (simple incremental)
    if "event_id" not in std.columns or std["event_id"].isna().all():
        # IDEA: In a production system, use a robust ID strategy (e.g. sequence in DB).
        std["event_id"] = range(1, len(std) + 1)

    # Ensure date is datetime and then convert to date (no time)
    std["event_date"] = pd.to_datetime(std["event_date"], errors="coerce")
    std["event_date"] = std["event_date"].dt.date

    # IDEA: Data quality – capture rows with null dates or coordinates
    # bad_rows = std[std["event_date"].isna() | std["latitude"].isna() | std["longitude"].isna()]
    # Save bad_rows to a QA table / data lake location.

    return std


def to_geodataframe(df: pd.DataFrame) -> gpd.GeoDataFrame:
    """
    Convert a standardized dataframe with latitude/longitude into a GeoDataFrame.

    Geometry is created as Point(lon, lat) in EPSG:4326.
    """
    geometry = [Point(xy) for xy in zip(df["longitude"], df["latitude"])]
    gdf = gpd.GeoDataFrame(df, geometry=geometry, crs="EPSG:4326")
    return gdf


def attach_counties(
    events_gdf: gpd.GeoDataFrame, county_gdf: gpd.GeoDataFrame
) -> gpd.GeoDataFrame:
    """
    Spatially join events with county polygons to derive 'event_county'.

    This follows the approach in the challenge starter code:
      - county_gdf has column 'event_county'
      - We use a spatial join to bring that onto each event point

    NOTE:
    - We rely on GeoPandas sjoin. In large-scale production, consider
      performance tuning with spatial indexes, tiling, or running
      the spatial join inside PostGIS.
    """
    # Ensure same CRS
    events = events_gdf.to_crs(county_gdf.crs)

    # Spatial join: point-in-polygon
    events_with_county = gpd.sjoin(
        events,
        county_gdf[["event_county", "geometry"]],
        how="left",
        predicate="within",
    )

    # sjoin adds index columns like 'index_right'; drop them
    events_with_county = events_with_county.drop(
        columns=[col for col in events_with_county.columns if col.startswith("index_")],
        errors="ignore",
    )

    return events_with_county


def align_schema_for_loading(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """
    Align columns in the GeoDataFrame to match the final DB schema.

    Keeps only the fields required by the target table, in the correct order.
    """
    cols = [
        "event_id",
        "event_date",
        "event_state",
        "event_county",
        "event_city",
        "event_type",
        "event_source",
        "geometry",
    ]

    missing = [c for c in cols if c not in gdf.columns]
    if missing:
        raise KeyError(
            f"Missing expected columns before loading to DB: {missing}. "
            "Please ensure transformations produced these fields."
        )

    # Re-order columns
    gdf = gdf[cols].copy()
    return gdf


def deduplicate_against_existing(
    existing_gdf: gpd.GeoDataFrame,
    new_gdf: gpd.GeoDataFrame,
) -> gpd.GeoDataFrame:
    """
    Rudimentary deduplication: drop new events that appear to already exist.

    Strategy:
      - Define a composite key of (event_date, event_state, event_city, event_type)
      - If a row with the same combination exists in existing_gdf, treat it as duplicate

    This is intentionally simple; in a production system we might:
      - Also consider geometry (within small distance threshold)
      - Use event_source and additional identifiers
      - Use a "match score" and manual review for ambiguous cases
    """
    keys = ["event_date", "event_state", "event_city", "event_type"]

    existing_keys = existing_gdf[keys].drop_duplicates()
    existing_keys["existing_flag"] = True

    merged = new_gdf.merge(
        existing_keys,
        on=keys,
        how="left",
    )

    deduped = merged[merged["existing_flag"].isna()].drop(columns=["existing_flag"])
    deduped = deduped.reset_index(drop=True)

    # IDEA: For observability, we might:
    #   - Log counts of duplicates vs unique
    #   - Persist duplicates separately for human review

    return deduped


def transform_ccc_data(
    raw_ccc_df: pd.DataFrame,
    county_gdf: gpd.GeoDataFrame,
    existing_gdf: gpd.GeoDataFrame,
) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Complete transformation pipeline for CCC data:

      1. Filter to configured year (e.g. 2021)
      2. Normalize columns to standard schema
      3. Convert to GeoDataFrame
      4. Spatial join to assign event_county
      5. Align final schema
      6. Deduplicate vs existing data

    Returns:
        final_new_events_gdf: deduplicated events ready to load
        raw_enriched_gdf:    full enriched GeoDataFrame (before dedup) for potential QA
    """
    year = config.year_filter

    filtered = filter_year(raw_ccc_df, year=year)
    normalized = normalize_ccc_columns(filtered)
    events_gdf = to_geodataframe(normalized)
    enriched = attach_counties(events_gdf, county_gdf)
    aligned = align_schema_for_loading(enriched)
    deduped = deduplicate_against_existing(existing_gdf, aligned)

    return deduped, enriched
