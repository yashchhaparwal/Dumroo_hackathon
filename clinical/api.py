"""HTTP front for the count-only query engine, and the web page that uses it."""
import json
import mimetypes
from pathlib import Path
from typing import Literal

import duckdb
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles

from . import query, visitor
from .history import History

WEB = Path(__file__).parent / "web"
mimetypes.add_type("text/javascript", ".js")  # some Windows setups register .js as plain text


def create_app(database: Path, demo: bool = False) -> FastAPI:
    app = FastAPI(title="Mini Clinical Data Platform", description="Counts only. Groups under 10 are refused.")
    con = duckdb.connect(str(database), read_only=True)
    # Shared by everyone, as there are no logins to tell people apart. Cleared on restart.
    history = History()

    @app.post("/api/count")
    def count(q: query.Query, request: Request, response: Response):
        cursor = con.cursor()
        try:
            if not demo:
                return query.count(cursor, q, history)
            answered = visitor.unpack(request.cookies.get(visitor.COOKIE))
            result = query.count(cursor, q, visitor.replay(cursor, answered))
        except query.QueryError as error:
            raise HTTPException(422, str(error)) from error
        if not result["refused"] and q not in answered:
            response.set_cookie(visitor.COOKIE, visitor.pack([*answered, q]), httponly=True, samesite="lax")
        return result

    @app.get("/api/concepts")
    def concepts(kind: Literal["diagnosis", "drug", "lab"], search: str = ""):
        return query.concepts(con.cursor(), kind, search)

    @app.get("/api/report")
    def report():
        """Row totals from the last run. It holds no patient data."""
        path = database.with_name("report.json")
        if not path.is_file():
            raise HTTPException(404, "No cleaning report found. Run the pipeline to create one.")
        return {**json.loads(path.read_text(encoding="utf-8")), "demo": demo}

    app.mount("/", StaticFiles(directory=WEB, html=True))  # last, so it cannot hide the routes above
    return app
