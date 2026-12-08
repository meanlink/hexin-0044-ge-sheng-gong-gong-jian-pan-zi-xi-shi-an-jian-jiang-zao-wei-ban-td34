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
    item = conn.execute(
        "INSERT INTO quiet_fits(survey_id,screen_code,dial_angle,fitter) VALUES (%s,%s,%s,%s) RETURNING *",
        (key, option["screen_code"], option["dial_angle"], actor),
    ).fetchone()
    conn.execute("UPDATE sound_surveys SET state='reserved' WHERE id=%s", (key,))
    return item
