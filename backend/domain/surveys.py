from core.errors import DomainError
from core.jobs import enqueue
from domain import power_grid, room


def find(conn, key, *, lock=False):
    query = "SELECT * FROM sound_surveys WHERE id=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(query, (key,)).fetchone()
    if row is None:
        raise DomainError(404, "Desk noise survey not found")
    return row


def begin(conn, code, points, actor):
    room.desk(conn, code, lock=True)
    if conn.execute(
        "SELECT 1 FROM sound_surveys WHERE desk_code=%s AND state='installed'", (code,)
    ).fetchone():
        raise DomainError(409, "This desk already holds an accepted screen fit")
    return conn.execute(
        "INSERT INTO sound_surveys(desk_code,taken_by,baseline) VALUES (%s,%s,%s) RETURNING *",
        (code, actor, points),
    ).fetchone()


def submit(conn, key, actor):
    row = find(conn, key, lock=True)
    if row["state"] != "observed" or row["taken_by"] != actor:
        raise DomainError(409, "Only the recording surveyor can submit an observed grid")
    if power_grid.exterior(row["baseline"]) < 42:
        raise DomainError(409, "Rear-row baseline needs a repeat above the quiet-room floor")
    job = enqueue(conn, "rank-screens", {"survey_id": key})
    conn.execute("UPDATE sound_surveys SET job_id=%s,state='queued' WHERE id=%s", (job["id"], key))
    return job
