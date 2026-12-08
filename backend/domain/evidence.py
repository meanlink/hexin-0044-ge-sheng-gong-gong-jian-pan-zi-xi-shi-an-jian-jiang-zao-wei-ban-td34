from core.errors import DomainError

MAX_HISTORY = 400
MIN_HISTORY = 18


def append(
    conn,
    *,
    source,
    outcome,
    keyboard_width_mm,
    height_mm,
    dial_angle,
    reading_delta,
    external_key,
    desk_code=None,
    screen_code=None,
    fit_id=None,
    batch_code=None,
):
    row = conn.execute(
        "INSERT INTO fit_evidence(source,outcome,keyboard_width_mm,height_mm,dial_angle,"
        "reading_delta,desk_code,screen_code,fit_id,batch_code,external_key) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (external_key) DO NOTHING RETURNING id",
        (source, outcome, keyboard_width_mm, height_mm, dial_angle, reading_delta,
         desk_code, screen_code, fit_id, batch_code, external_key),
    ).fetchone()
    return row["id"] if row is not None else None


def watermark(conn):
    row = conn.execute("SELECT coalesce(max(id),0) AS id FROM fit_evidence").fetchone()
    return row["id"]


def snapshot(conn):
    """Return ``(watermark, rows)`` from one statement.

    A single statement observes one database snapshot, so a batch backfill or
    verification committing at the same time can never contribute only part
    of its rows to the desks being ranked.  Rows are the newest ``MAX_HISTORY``
    entries, ordered oldest to newest.
    """
    row = conn.execute(
        "SELECT (SELECT coalesce(max(id),0) FROM fit_evidence) AS until, "
        "coalesce((SELECT jsonb_agg(jsonb_build_object("
        "  'keyboard_width_mm', e.keyboard_width_mm, 'height_mm', e.height_mm, "
        "  'dial_angle', e.dial_angle, 'reading_delta', e.reading_delta) ORDER BY e.id) "
        " FROM (SELECT * FROM fit_evidence ORDER BY id DESC LIMIT %s) e), '[]'::jsonb) AS rows",
        (MAX_HISTORY,),
    ).fetchone()
    return row["until"], row["rows"]


def record_fit_snapshot(conn, fit, desk_code, *, source="verification"):
    if fit["keyboard_width_mm"] is None or fit["height_mm"] is None:
        raise DomainError(409, "The accepted fit has no stored desk and screen dimensions")
    outcome = "installed" if fit["status"] == "installed" else "rejected"
    return append(
        conn,
        source=source,
        outcome=outcome,
        keyboard_width_mm=fit["keyboard_width_mm"],
        height_mm=fit["height_mm"],
        dial_angle=fit["dial_angle"],
        reading_delta=max(-30.0, min(30.0, fit["actual_delta"])),
        desk_code=desk_code,
        screen_code=fit["screen_code"],
        fit_id=fit["id"],
        external_key=f"fit:{fit['id']}",
    )


def batch_status(conn, code):
    row = conn.execute(
        "SELECT code, created_by, created_at FROM evidence_batches WHERE code=%s", (code,)
    ).fetchone()
    if row is None:
        raise DomainError(404, "Backfill batch not found")
    counts = conn.execute(
        "SELECT count(*) AS entries, max(id) AS last_id FROM fit_evidence WHERE batch_code=%s",
        (code,),
    ).fetchone()
    return {**row, "entries": counts["entries"], "last_evidence_id": counts["last_id"]}


def backfill(conn, code, entries, actor):
    """Apply a historical measurement batch exactly once.

    The batch is written inside the caller's transaction; an interrupted
    request rolls back and resuming with the same batch code completes it.
    A repeated entry key is ignored, and a key that was previously applied
    with different values is refused rather than silently rewritten.  Each
    entry asks whether it already exists *after* the previous entries of
    this request were written, so a batch that is replayed in one call never
    double-counts.
    """
    existing_batch = conn.execute(
        "SELECT created_by FROM evidence_batches WHERE code=%s", (code,)
    ).fetchone()
    if existing_batch is not None and existing_batch["created_by"] != actor:
        raise DomainError(409, "This backfill batch belongs to another surveyor")
    conn.execute(
        "INSERT INTO evidence_batches(code,created_by) VALUES (%s,%s) "
        "ON CONFLICT (code) DO NOTHING",
        (code, actor),
    )
    inserted = duplicates = 0
    for entry in entries:
        external_key = f"backfill:{code}:{entry.key}"
        existing = conn.execute(
            "SELECT keyboard_width_mm,height_mm,dial_angle,reading_delta,outcome "
            "FROM fit_evidence WHERE external_key=%s", (external_key,)
        ).fetchone()
        if existing is not None:
            same = (
                existing["keyboard_width_mm"] == entry.keyboard_width_mm
                and existing["height_mm"] == entry.height_mm
                and existing["dial_angle"] == entry.dial_angle
                and existing["reading_delta"] == entry.reading_delta
                and existing["outcome"] == entry.outcome
            )
            if not same:
                raise DomainError(409, "A retried batch entry carries different measurement values")
            duplicates += 1
            continue
        evidence_id = append(
            conn,
            source="backfill",
            outcome=entry.outcome,
            keyboard_width_mm=entry.keyboard_width_mm,
            height_mm=entry.height_mm,
            dial_angle=entry.dial_angle,
            reading_delta=entry.reading_delta,
            desk_code=entry.desk_code,
            screen_code=entry.screen_code,
            batch_code=code,
            external_key=external_key,
        )
        if evidence_id is None:
            duplicates += 1
        else:
            inserted += 1
    status = batch_status(conn, code)
    return {"batch": status, "inserted": inserted, "duplicates": duplicates,
            "watermark": watermark(conn)}
