"""Public demo site, for Vercel. It makes its own patients: no hackathon data is uploaded.

To run it on your own computer: uvicorn app:app
"""
import tempfile
from pathlib import Path

from clinical import pipeline, sample
from clinical.api import create_app

_folder = Path(tempfile.mkdtemp())
_database = _folder / "out" / "demo.duckdb"
pipeline.run(sample.write(_folder / "data", sample.population()), _database, _folder / "key")

app = create_app(_database, demo=True)
