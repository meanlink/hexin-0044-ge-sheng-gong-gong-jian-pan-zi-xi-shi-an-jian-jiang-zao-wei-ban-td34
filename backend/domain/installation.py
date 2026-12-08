from core.errors import DomainError
from domain import power_grid, surveys


def find(conn, fit_id):
    row = conn.execute("SELECT * FROM quiet_fits WHERE id=%s", (fit_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Screen fitting reservation not found")
    return row


def observe(conn, key, after, actor):
    current = find(conn, key)
    survey = surveys.find(conn, current["survey_id"], lock=True)
    current = find(conn, key)
    if current["status"] != "reserved" or survey["state"] != "reserved" or current["fitter"] == actor:
        raise DomainError(409, "The reservation needs an independent post-fit measurement")
    original = survey["baseline"]
    drop = power_grid.exterior(original) - power_grid.exterior(after)
    rejected = drop < 3 or any(new > before + 1 for new, before in zip(after[6:], original[6:], strict=True))
    status = "rejected" if rejected else "installed"
    saved = conn.execute(
        "UPDATE quiet_fits SET status=%s,observed=%s,witnessed_by=%s,actual_delta=%s WHERE id=%s RETURNING *",
        (status, after, actor, drop, key),
    ).fetchone()
    conn.execute("UPDATE sound_surveys SET state=%s WHERE id=%s",
                 ("scored" if rejected else "installed", survey["id"]))
    return saved
