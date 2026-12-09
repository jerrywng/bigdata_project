"""Retrieve the original UCI hourly CSV without transforming its bytes."""
import hashlib
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

SOURCE_URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
SOURCE_BYTES = 1_156_736
SOURCE_SHA256 = "e03de4ee4ef4dc376ac6e04bf829673c6269e8eba5c60fa121640fa2f829504f"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_source(path: Path) -> None:
    if path.stat().st_size != SOURCE_BYTES or sha256(path) != SOURCE_SHA256:
        raise ValueError(f"{path} differs from the pinned UCI hour.csv")


def download_source(directory: Path) -> Path:
    path = directory / "hour.csv"
    with urlopen(SOURCE_URL, timeout=60) as response:
        payload = response.read()
    with ZipFile(BytesIO(payload)) as archive:
        path.write_bytes(archive.read("hour.csv"))
    validate_source(path)
    return path
