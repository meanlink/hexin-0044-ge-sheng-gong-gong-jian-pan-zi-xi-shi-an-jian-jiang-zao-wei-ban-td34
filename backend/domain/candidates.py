from core.errors import DomainError
from domain import desk_geometry, kernel_fit, room, surveys


def list_for(conn, key):
    surveys.find(conn, key)
    return conn.execute(
        "SELECT * FROM acoustic_candidates WHERE survey_id=%s ORDER BY predicted_delta DESC NULLS LAST,screen_code,dial_angle",
        (key,),
    ).fetchall()


def rank(conn, key):
    survey = surveys.find(conn, key, lock=True)
    if survey["state"] != "queued":
        raise DomainError(409, "Survey no longer awaits ranking")
    desk = room.desk(conn, survey["desk_code"])
    history = conn.execute("SELECT * FROM quiet_fit_trials ORDER BY code LIMIT 300").fetchall()
    if len(history) < 18:
        conn.execute("UPDATE sound_surveys SET state='observed' WHERE id=%s", (key,))
        return {"survey_id": key, "state": "observed", "reason": "Insufficient historical trial fits"}
    model = kernel_fit.train(history)
    usable = blocked = 0
    for screen in room.shelf(conn):
        for angle in desk_geometry.ANGLES:
            clearance, conflict = desk_geometry.check(desk, screen, angle)
            delta = None
            if conflict is None:
                usable += 1
                delta = kernel_fit.estimate(model, desk["keyboard_width_mm"], screen["height_mm"], angle)
            else:
                blocked += 1
            conn.execute(
                "INSERT INTO acoustic_candidates(survey_id,screen_code,dial_angle,predicted_delta,clearance_mm,conflict) "
                "VALUES (%s,%s,%s,%s,%s,%s)", (key, screen["code"], angle, delta, clearance, conflict),
            )
    conn.execute("UPDATE sound_surveys SET state='scored' WHERE id=%s", (key,))
    return {"survey_id": key, "trained": len(history), "model": "rbf_kernel_ridge", "eligible": usable, "blocked": blocked}
