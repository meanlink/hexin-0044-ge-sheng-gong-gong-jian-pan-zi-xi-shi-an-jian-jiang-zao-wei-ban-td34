from core.db import transaction
from core.errors import DomainError
from domain import candidates, evidence, power_grid, surveys


def find(conn, fit_id, *, lock=False):
    query = "SELECT * FROM quiet_fits WHERE id=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(query, (fit_id,)).fetchone()
    if row is None:
        raise DomainError(404, "Screen fitting reservation not found")
    return row


def observe(conn, key, after, actor):
    current = find(conn, key, lock=True)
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
    if saved["keyboard_width_mm"] is None or saved["height_mm"] is None:
        stored = conn.execute(
            "SELECT d.keyboard_width_mm, s.height_mm "
            "FROM study_desks d, felt_screens s "
            "WHERE d.code=%s AND s.code=%s",
            (survey["desk_code"], saved["screen_code"]),
        ).fetchone()
        saved = conn.execute(
            "UPDATE quiet_fits SET keyboard_width_mm=%s,height_mm=%s WHERE id=%s RETURNING *",
            (stored["keyboard_width_mm"], stored["height_mm"], key),
        ).fetchone()
    # Both late and rejected measurements become evidence for later rankings.
    evidence.record_fit_snapshot(conn, saved, survey["desk_code"])
    conn.execute(
        "UPDATE sound_surveys SET evidence_watermark=(SELECT coalesce(max(id),0) FROM fit_evidence) "
        "WHERE id=%s", (survey["id"],),
    )
    return saved


def rescore_after_verification():
    """Rebuild unresolved candidate lists once the verification has committed.

    Runs in a separate transaction: the verifying request still holds the
    desk's row lock, and re-ranking must be able to wait for that lock rather
    than deadlock against itself.
    """
    with transaction() as conn:
        return candidates.rescore_pending(conn)
