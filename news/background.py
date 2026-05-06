from __future__ import annotations

import threading

from .services.scraper import run_search_job

_running_jobs: dict[int, threading.Thread] = {}


def start_job(job_id: int) -> bool:
    existing = _running_jobs.get(job_id)
    if existing and existing.is_alive():
        return False

    thread = threading.Thread(target=_run_and_cleanup, args=(job_id,), daemon=True)
    _running_jobs[job_id] = thread
    thread.start()
    return True


def _run_and_cleanup(job_id: int) -> None:
    try:
        run_search_job(job_id)
    finally:
        _running_jobs.pop(job_id, None)
