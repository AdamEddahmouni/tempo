"""W8: the API's SQLite connections survive FastAPI's thread hand-off."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from app.store.database import Database


def test_a_connection_may_be_closed_on_another_thread(settings):
    # FastAPI opens a sync dependency's connection on one worker thread and runs
    # its teardown on another; under uvicorn this raised ProgrammingError (500s).
    database = Database(settings.db_path)
    database.initialize()
    holder: dict = {}
    opener = threading.Thread(target=lambda: holder.setdefault("c", database.connect()))
    opener.start()
    opener.join()

    holder["c"].execute("SELECT 1").fetchone()
    holder["c"].close()


def test_parallel_reads_like_the_frontend_issues_all_succeed(client):
    paths = ["/api/deals?view=attention"] + [
        f"/api/deals/deal_show_00{i}{suffix}" for i in range(1, 7) for suffix in ("", "/timeline")
    ]
    with ThreadPoolExecutor(max_workers=8) as pool:
        statuses = list(pool.map(lambda p: client.get(p).status_code, paths))
    assert statuses == [200] * len(paths)
