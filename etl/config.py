import os
from dataclasses import dataclass


@dataclass
class DataverseConfig:
    # Harvard Dataverse fileId for CCC 2021-2024 dataset (given in assignment)
    file_id: str = "10822959"
    base_url: str = "https://dataverse.harvard.edu"
    file_format: str = "tab"  # Harvard Dataverse default export is TSV (.tab)

    # API endpoint to stream data without saving locally
    @property
    def download_url(self) -> str:
        return f"{self.base_url}/api/access/datafile/{self.file_id}"

    @property
    def delimiter(self) -> str:
        """
        Return the delimiter expected by pandas for this dataset, based on declared format.
        """
        if self.file_format.lower() in {"tab", "tsv"}:
            return "\t"
        return ","


@dataclass
class PathsConfig:
    # Existing dataset file name in current working directory
    existing_geojson: str = "Data Engineer Test Dataset.geojson"


@dataclass
class CountyConfig:
    # County GeoJSON (FIPS counties) from Plotly GitHub (provided in assignment)
    counties_url: str = (
        "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json"
    )


@dataclass
class DatabaseConfig:
    # Expect a DATABASE_URL env var, e.g.
    # postgresql+psycopg2://user:password@localhost:5432/base_ops
    url: str = os.environ.get(
        "DATABASE_URL", "postgresql+psycopg2://saad:123@localhost:5432/base_ops"
    )
    # Target table name for events
    events_table: str = "events"


@dataclass
class ETLConfig:
    year_filter: int = 2021  # only ingest 2021 events
    dataverse: DataverseConfig = DataverseConfig()
    paths: PathsConfig = PathsConfig()
    counties: CountyConfig = CountyConfig()
    db: DatabaseConfig = DatabaseConfig()


# Helper: single config instance to import elsewhere
config = ETLConfig()
