from core.errors import DomainError


def desk(conn, code, *, lock=False):
    query = "SELECT * FROM study_desks WHERE code=%s" + (" FOR UPDATE" if lock else "")
    row = conn.execute(query, (code,)).fetchone()
    if row is None:
        raise DomainError(404, "Study desk not found")
    return row


def add_desk(conn, dto):
    return conn.execute(
        "INSERT INTO study_desks(code,room,rear_clearance_mm,keyboard_width_mm) "
        "VALUES (%(code)s,%(room)s,%(rear_clearance_mm)s,%(keyboard_width_mm)s) RETURNING *", dto.model_dump(),
    ).fetchone()


def shelf(conn):
    return conn.execute(
        "SELECT s.*, coalesce(f.status,'free') AS availability "
        "FROM felt_screens s LEFT JOIN quiet_fits f ON f.screen_code=s.code AND f.status IN ('reserved','installed') "
        "ORDER BY s.code"
    ).fetchall()
