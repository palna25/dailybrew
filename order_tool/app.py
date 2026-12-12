"""Minimal Flask web UI for the Daily Brew internal support tool (Part C)."""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
import sqlite3
import sys

from flask import Flask, g, render_template, request

# Ensure `python order_tool/app.py` from repo root can import `order_tool.core`.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from order_tool import core

MAX_QUERY_LENGTH = 100


def create_app(
    db_path: str | Path = core.DEFAULT_DB_PATH,
    now: datetime | str | None = None,
    rebuild: bool = False,
) -> Flask:
    """Create and configure the Flask support app."""
    app = Flask(__name__, template_folder="templates")
    app.jinja_env.autoescape = True

    ref_now = core.parse_now(now)
    resolved_db = Path(db_path)

    # Build (or rebuild) the SQLite database once on startup if needed.
    startup_conn = core.build_db(resolved_db, rebuild=rebuild)
    startup_conn.close()

    def get_db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = core.build_db(resolved_db, rebuild=False)
        return g.db

    @app.teardown_appcontext
    def close_db(_exc: BaseException | None) -> None:
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    @app.get("/")
    def index() -> str:
        conn = get_db()
        raw_query = request.args.get("q", "").strip()
        query_error: str | None = None
        search_result: dict[str, object] | None = None

        if raw_query:
            if len(raw_query) > MAX_QUERY_LENGTH:
                query_error = (
                    f"Search query is too long ({len(raw_query)} characters). "
                    f"Maximum allowed is {MAX_QUERY_LENGTH} characters."
                )
            else:
                search_result = core.search(conn, raw_query, now=ref_now)

        open_tickets = core.open_tickets_view(conn, now=ref_now)
        flags = core.flags_summary(conn, now=ref_now)

        return render_template(
            "index.html",
            now_display=ref_now.isoformat(timespec="seconds"),
            query=raw_query,
            max_query_length=MAX_QUERY_LENGTH,
            query_error=query_error,
            search_result=search_result,
            open_tickets=open_tickets,
            flags=flags,
        )

    return app


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the Daily Brew internal 'Where is my order?' support page."
    )
    parser.add_argument(
        "--now",
        default=core.DEFAULT_NOW.isoformat(timespec="seconds"),
        help="Reference ISO timestamp (default: dataset reference time).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Local port to bind on 127.0.0.1 (default: 5000).",
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Rebuild order_tool/orders.db from CSVs on startup.",
    )
    args = parser.parse_args()

    app = create_app(db_path=core.DEFAULT_DB_PATH, now=args.now, rebuild=args.rebuild)
    app.run(host="127.0.0.1", port=args.port, debug=False)


if __name__ == "__main__":
    main()
