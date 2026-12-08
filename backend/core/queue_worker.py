import logging
import signal
import threading
import time

from psycopg.types.json import Jsonb

from core.db import transaction
from core.errors import DomainError
from core.readiness import heartbeat
from domain.tasks import run

log = logging.getLogger(__name__)
stop = threading.Event()


def publish_heartbeat():
    while not stop.is_set():
        try:
            heartbeat()
        except Exception:
            log.exception("Cannot update heartbeat")
        stop.wait(3)


def perform_one() -> bool:
    with transaction() as conn:
        jobs = conn.execute(
            "SELECT id, kind, payload FROM jobs WHERE status='queued' "
            "ORDER BY id LIMIT 50 FOR UPDATE SKIP LOCKED"
        ).fetchall()
        if not jobs:
            return False
        if all(job["kind"] == "rank-screens" for job in jobs):
            # Rank the whole visible queue together: one evidence snapshot,
            # one model, so a 20-desk morning burst is scored in one pass.
            from domain.candidates import rank_queued

            results, _until, _trained = rank_queued(
                conn, [job["payload"]["survey_id"] for job in jobs]
            )
            for job in jobs:
                ok, value = results[job["payload"]["survey_id"]]
                if not ok:
                    conn.execute(
                        "UPDATE jobs SET status='failed', error=%s, completed_at=now() WHERE id=%s",
                        (value if isinstance(value, str) else "Ranking was not possible", job["id"]),
                    )
                    continue
                try:
                    with conn.transaction():
                        conn.execute(
                            "UPDATE jobs SET status='succeeded', result=%s, completed_at=now() WHERE id=%s",
                            (Jsonb(value), job["id"]),
                        )
                except Exception:
                    log.exception("Job %s could not be completed", job["id"])
            return True
        job = jobs[0]
        try:
            with conn.transaction():
                result = Jsonb(run(conn, job["kind"], job["payload"]))
                conn.execute(
                    "UPDATE jobs SET status='succeeded', result=%s, completed_at=now() WHERE id=%s",
                    (result, job["id"]),
                )
        except DomainError as exc:
            conn.execute(
                "UPDATE jobs SET status='failed', error=%s, completed_at=now() WHERE id=%s",
                (exc.detail, job["id"]),
            )
        except Exception:
            log.exception("Job %s failed", job["id"])
            conn.execute(
                "UPDATE jobs SET status='failed', error='Internal calculation error', completed_at=now() WHERE id=%s",
                (job["id"],),
            )
        return True


def main():
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    logging.basicConfig(level=logging.INFO)
    with transaction() as conn:
        conn.execute("SELECT 1 FROM jobs LIMIT 1")
    threading.Thread(target=publish_heartbeat, daemon=True).start()
    while not stop.is_set():
        try:
            if not perform_one():
                stop.wait(0.25)
        except Exception:
            log.exception("Worker could not transact")
            time.sleep(1)


if __name__ == "__main__":
    main()
