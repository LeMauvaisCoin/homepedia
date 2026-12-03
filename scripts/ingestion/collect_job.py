"""Run an allowlisted bronze collection and emit file progress for the queue worker."""

import json
import os
import sys
import threading
import time
from contextlib import redirect_stdout
from datetime import UTC, date, datetime

from collect_files import SOURCES, Source, client, collect, collect_entries, report
from collect_paged import HANDLERS


def progress(completed: int, total: int) -> None:
    sys.stdout.write(json.dumps({"completed": completed, "total": total}) + "\n")
    sys.stdout.flush()


def watch_worker(worker_pid: int) -> None:
    # A supervisor SIGKILL cannot run the parent's subprocess cleanup.
    while os.getppid() == worker_pid:
        time.sleep(1)
    os._exit(5)


def main(source: str, snapshot_day: str, worker_pid: str) -> int:
    expected_parent = int(worker_pid)
    if os.getppid() != expected_parent:
        return 5
    threading.Thread(target=watch_worker, args=(expected_parent,), daemon=True).start()
    day = date.fromisoformat(snapshot_day).strftime("%Y%m%d")
    started = datetime.now(UTC)
    sources: list[Source] = json.loads(SOURCES.read_text())
    selected = [item for item in sources if item["source"] == source]
    handler = HANDLERS.get(source)
    if not selected and handler is None:
        return 2

    with client() as s3:
        if handler is not None:
            entries = handler(s3, day, "", progress)
        else:
            entries = collect_entries(lambda item: collect(s3, item, day), selected, 4, progress)
        if not entries:
            return 3
        # The existing report writes the canonical R2 manifest and indexes it in MongoDB.
        with redirect_stdout(sys.stderr):
            manifest = report(s3, started, entries)
    sys.stdout.write(
        json.dumps({"completed": len(entries), "total": len(entries), "manifest": manifest}) + "\n"
    )
    return 1 if any(entry["status"] == "failed" for entry in entries) else 0


if __name__ == "__main__":
    try:
        exit_code = main(*sys.argv[1:])
    except Exception as error:
        sys.stderr.write(f"Bronze collection error: {type(error).__name__}\n")
        exit_code = 4
    sys.exit(exit_code)
