import io
import logging
from typing import Tuple

import geopandas as gpd
import pandas as pd
import requests

from .config import config

logger = logging.getLogger(__name__)


def load_existing_events() -> gpd.GeoDataFrame:
    """
    Load the existing 2021 event dataset from local GeoJSON.

    This file represents the current database snapshot as per the challenge.
    """
    gdf = gpd.read_file(config.paths.existing_geojson)

    # Ensure a consistent CRS
    if gdf.crs is None:
        # We know these are lat/lon coordinates, so default to WGS84
        gdf = gdf.set_crs(epsg=4326)
    else:
        gdf = gdf.to_crs(epsg=4326)

    return gdf


def fetch_ccc_raw_dataframe() -> pd.DataFrame:
    """
    Fetch the Crowd Counting Consortium 2021-2024 dataset from Harvard Dataverse.

    We use the Dataverse 'access/datafile/{fileId}' API and stream into memory
    without persisting to local disk.

    NOTE:
    - The Dataverse export defaults to `.tab` (TSV). Adjust `DataverseConfig.file_format`
      if a different export is used.
    """
    url = config.dataverse.download_url
    logger.info("Requesting CCC dataset from %s", url)
    response = requests.get(url, stream=True)
    response.raise_for_status()

    # IDEA: If the file is large, consider processing it in streaming chunks instead
    # of loading into memory all at once.

    content = response.content

    delimiter = config.dataverse.delimiter
    logger.info(
        "Parsing CCC dataset as %s with delimiter '%s'",
        config.dataverse.file_format.upper(),
        "\\t" if delimiter == "\t" else delimiter,
    )

    bytestream = io.BytesIO(content)
    df = pd.read_csv(bytestream, sep=delimiter)

    return df


def load_county_geometries() -> gpd.GeoDataFrame:
    """
    Load US county polygons from the provided Plotly/GeoJSON URL.

    This follows the starter code from the challenge:
    - Normalize column names
    - Keep county name and geometry
    - Title-case the county name to match event_county style
    """
    county_gdf = gpd.read_file(config.counties.counties_url)
    county_gdf.columns = county_gdf.columns.str.lower()
    county_gdf = (
        county_gdf[["name", "geometry"]].copy().rename(columns={"name": "event_county"})
    )
    county_gdf["event_county"] = county_gdf["event_county"].str.title()

    # Ensure CRS is WGS84
    if county_gdf.crs is None:
        county_gdf = county_gdf.set_crs(epsg=4326)
    else:
        county_gdf = county_gdf.to_crs(epsg=4326)

    return county_gdf


def load_all_sources() -> Tuple[gpd.GeoDataFrame, pd.DataFrame, gpd.GeoDataFrame]:
    """
    Convenience helper: load all upstream sources in one call.

    Returns:
        existing_gdf: GeoDataFrame of existing events
        raw_ccc_df:   raw CCC dataframe as loaded from Dataverse
        county_gdf:   county polygons for spatial join
    """
    existing_gdf = load_existing_events()
    raw_ccc_df = fetch_ccc_raw_dataframe()
    county_gdf = load_county_geometries()
    return existing_gdf, raw_ccc_df, county_gdf
