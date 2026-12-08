from core.errors import DomainError
from domain import surveys


def reserve(conn, key, item, actor):
    survey = surveys.find(conn, key, lock=True)
    if survey["state"] != "scored" or survey["taken_by"] != actor:
        raise DomainError(409, "Recording surveyor must use a scored survey to place a reservation")
    option = conn.execute(
        "SELECT c.* FROM acoustic_candidates c JOIN felt_screens s ON s.code=c.screen_code "
        "WHERE c.survey_id=%s AND c.screen_code=%s AND c.dial_angle=%s FOR UPDATE OF s",
        (key, item.screen_code, item.dial_angle),
    ).fetchone()
    if option is None or option["conflict"] is not None:
        raise DomainError(409, "This screen and angle fail the desk coverage or vent clearance rule")
    if option["predicted_delta"] is None:
        raise DomainError(409, "This option still needs a ranking estimate")
    placed = conn.execute(
        "INSERT INTO quiet_fits"
        "(survey_id,screen_code,dial_angle,fitter,keyboard_width_mm,height_mm) "
        "SELECT %s,c.screen_code,c.dial_angle,%s,d.keyboard_width_mm,s.height_mm "
        "FROM acoustic_candidates c "
        "JOIN sound_surveys v ON v.id=c.survey_id "
        "JOIN study_desks d ON d.code=v.desk_code "
        "JOIN felt_screens s ON s.code=c.screen_code "
        "WHERE c.survey_id=%s AND c.screen_code=%s AND c.dial_angle=%s "
        "RETURNING *",
        (key, actor, key, option["screen_code"], option["dial_angle"]),
    ).fetchone()
    conn.execute("UPDATE sound_surveys SET state='reserved' WHERE id=%s", (key,))
    return placed
