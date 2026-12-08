from core.errors import DomainError
from domain import desk_geometry, evidence, kernel_fit, power_grid, room, surveys


def _candidate_shapes(conn, survey):
    desk = room.desk(conn, survey["desk_code"])
    shapes = []
    for screen in room.shelf(conn):
        for angle in desk_geometry.ANGLES:
            clearance, conflict = desk_geometry.check(desk, screen, angle)
            shapes.append(
                {
                    "screen_code": screen["code"],
                    "dial_angle": angle,
                    "clearance_mm": clearance,
                    "conflict": conflict,
                    "width_mm": desk["keyboard_width_mm"],
                    "height_mm": screen["height_mm"],
                }
            )
    return shapes


def _score(conn, key, survey, model, until):
    shapes = _candidate_shapes(conn, survey)
    open_shapes = [shape for shape in shapes if shape["conflict"] is None]
    predictions = kernel_fit.estimate_many(
        model,
        [(shape["width_mm"], shape["height_mm"], shape["dial_angle"]) for shape in open_shapes],
    )
    delta_by_pair = {
        (shape["screen_code"], shape["dial_angle"]): value
        for shape, value in zip(open_shapes, predictions, strict=True)
    }
    usable = blocked = 0
    for shape in shapes:
        if shape["conflict"] is None:
            usable += 1
        else:
            blocked += 1
        conn.execute(
            "INSERT INTO acoustic_candidates"
            "(survey_id,screen_code,dial_angle,predicted_delta,clearance_mm,conflict) "
            "VALUES (%s,%s,%s,%s,%s,%s) "
            "ON CONFLICT (survey_id,screen_code,dial_angle) DO UPDATE SET "
            "predicted_delta=EXCLUDED.predicted_delta, "
            "clearance_mm=EXCLUDED.clearance_mm, conflict=EXCLUDED.conflict",
            (key, shape["screen_code"], shape["dial_angle"],
             delta_by_pair.get((shape["screen_code"], shape["dial_angle"])),
             shape["clearance_mm"], shape["conflict"]),
        )
    conn.execute(
        "UPDATE sound_surveys SET state='scored', evidence_watermark=%s WHERE id=%s",
        (until, key),
    )
    return usable, blocked


def list_for(conn, key):
    surveys.find(conn, key)
    return conn.execute(
        "SELECT * FROM acoustic_candidates WHERE survey_id=%s "
        "ORDER BY predicted_delta DESC NULLS LAST,screen_code,dial_angle",
        (key,),
    ).fetchall()


def rank(conn, key):
    survey = surveys.find(conn, key, lock=True)
    if survey["state"] != "queued":
        raise DomainError(409, "Survey no longer awaits ranking")
    until, history = evidence.snapshot(conn)
    if len(history) < evidence.MIN_HISTORY:
        conn.execute("UPDATE sound_surveys SET state='observed' WHERE id=%s", (key,))
        return {"survey_id": key, "state": "observed", "reason": "Insufficient historical trial fits"}
    model = kernel_fit.train(history)
    usable, blocked = _score(conn, key, survey, model, until)
    return {"survey_id": key, "trained": len(history), "model": "rbf_kernel_ridge",
            "evidence_watermark": until, "eligible": usable, "blocked": blocked}


def rank_batch(conn, keys):
    """Rank several waiting desks against one evidence snapshot and one model."""
    keys = sorted(dict.fromkeys(keys))
    until, history = evidence.snapshot(conn)
    locked = [surveys.find(conn, key, lock=True) for key in keys]
    for survey in locked:
        if survey["state"] not in ("observed", "queued", "scored"):
            raise DomainError(409, f"Survey {survey['id']} already holds a placed screen")
        if power_grid.exterior(survey["baseline"]) < 42:
            raise DomainError(409, "Rear-row baseline needs a repeat above the quiet-room floor")
    if len(history) < evidence.MIN_HISTORY:
        for survey in locked:
            conn.execute("UPDATE sound_surveys SET state='observed' WHERE id=%s", (survey["id"],))
        return {"state": "observed", "reason": "Insufficient historical trial fits",
                "trained": len(history), "watermark": until, "desks": []}
    model = kernel_fit.train(history)
    results = []
    for survey in locked:
        usable, blocked = _score(conn, survey["id"], survey, model, until)
        results.append({"survey_id": survey["id"], "eligible": usable, "blocked": blocked})
    return {"survey_id": keys, "trained": len(history), "model": "rbf_kernel_ridge",
            "evidence_watermark": until, "desks": results}


def rescore_pending_committed():
    """Run :func:`rescore_pending` in its own transaction after a commit."""
    from core.db import transaction

    with transaction() as conn:
        return rescore_pending(conn)


def rank_queued(conn, keys):
    """Rank queued worker jobs from one snapshot; report each job separately.

    A single desk that no longer awaits ranking fails its own job without
    discarding the healthy desks in the same pass.  The snapshot is taken
    *before* any desk is locked, so evidence that lands while this pass waits
    for a desk either lands before the snapshot or is picked up by a later
    pass — a desk never mixes bases.
    """
    keys = sorted(dict.fromkeys(keys))
    until, history = evidence.snapshot(conn)
    trained = len(history)
    results = {}
    if trained < evidence.MIN_HISTORY:
        for key in keys:
            survey = surveys.find(conn, key, lock=True)
            if survey["state"] == "queued":
                conn.execute("UPDATE sound_surveys SET state='observed' WHERE id=%s", (key,))
            results[key] = (False, "Insufficient historical trial fits")
        return results, until, trained
    model = kernel_fit.train(history)
    for key in keys:
        try:
            survey = surveys.find(conn, key, lock=True)
            if survey["state"] != "queued":
                raise DomainError(409, "Survey no longer awaits ranking")
            usable, blocked = _score(conn, key, survey, model, until)
            results[key] = (True, {"survey_id": key, "trained": trained,
                                   "model": "rbf_kernel_ridge", "evidence_watermark": until,
                                   "eligible": usable, "blocked": blocked})
        except DomainError as exc:
            results[key] = (False, exc.detail)
    return results, until, trained


def rescore_pending(conn):
    """Re-rank unresolved boards after new evidence lands.

    Must run in its own transaction, after the request that added the evidence
    has committed, so this transaction holds no other row locks and can wait
    for any in-flight ranking to finish.  Waiting matters: an in-flight
    ranking may have taken an older snapshot, and rescoring afterwards gives
    the desk a single, post-evidence basis.  Signed desks are skipped because
    their reservation keeps the board and angle chosen at signing time, and
    queued desks still waiting for their job are left to that job, which will
    take a fresh snapshot.
    """
    until, history = evidence.snapshot(conn)
    if len(history) < evidence.MIN_HISTORY:
        return 0
    model = kernel_fit.train(history)
    rescored = 0
    rows = conn.execute(
        "SELECT id FROM sound_surveys WHERE state IN ('scored','queued') ORDER BY id"
    ).fetchall()
    for row in rows:
        survey = surveys.find(conn, row["id"], lock=True)
        if survey["state"] != "scored":
            continue
        if conn.execute(
            "SELECT 1 FROM quiet_fits WHERE survey_id=%s AND status IN ('reserved','installed')",
            (survey["id"],),
        ).fetchone():
            continue
        _score(conn, survey["id"], survey, model, until)
        rescored += 1
    return rescored
