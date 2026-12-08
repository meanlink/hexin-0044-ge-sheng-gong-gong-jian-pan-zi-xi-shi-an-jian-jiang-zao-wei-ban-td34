from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import candidates, evidence, installation, power_grid, reservations, room, surveys
from domain.contracts import BackfillBatch, BatchRank, Code, DeskEntry, FitEntry, GridEntry

router = APIRouter()


@router.get("/desks/{code}", tags=["Reading room"])
def get_desk(code: Code, _user=Depends(allow())):
    with transaction() as conn:
        return room.desk(conn, code)


@router.post("/desks", status_code=201, tags=["Reading room"])
def establish_desk(body: DeskEntry, _user=Depends(allow("admin"))):
    with transaction() as conn:
        return room.add_desk(conn, body)


@router.get("/screen-shelf", tags=["Reading room"])
def screen_shelf(_user=Depends(allow())):
    with transaction() as conn:
        return {"screens": room.shelf(conn)}


@router.post("/desks/{code}/noise-surveys", status_code=201, tags=["Grid survey"])
def begin(code: Code, body: GridEntry, user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return surveys.begin(conn, code, body.points_dba, user["id"])


@router.get("/surveys/{key}", tags=["Grid survey"])
def survey(key: int, _user=Depends(allow())):
    with transaction() as conn:
        row = surveys.find(conn, key)
        return {**row, "baseline_grid": power_grid.read_grid(row["baseline"])}


@router.post("/surveys/{key}/rank-screens", status_code=202, tags=["Screen options"])
def rank(key: int, user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return surveys.submit(conn, key, user["id"])


@router.post("/surveys/rank-screens", status_code=202, tags=["Screen options"])
def rank_batch(body: BatchRank, _user=Depends(allow("operator","admin"))):
    """Rank up to 100 waiting desks from one evidence snapshot in one pass."""
    with transaction() as conn:
        return candidates.rank_batch(conn, body.survey_ids)


@router.post("/evidence/backfill", status_code=201, tags=["Screen options"])
def backfill(body: BackfillBatch, user=Depends(allow("operator","admin"))):
    """Record a replayed measurement batch exactly once and re-rank unresolved desks."""
    with transaction() as conn:
        result = evidence.backfill(conn, body.batch_code, body.entries, user["id"])
    result["rescored"] = candidates.rescore_pending_committed()
    return result


@router.get("/evidence/batches/{code}", tags=["Screen options"])
def batch(code: str, _user=Depends(allow())):
    with transaction() as conn:
        return evidence.batch_status(conn, code)


@router.get("/evidence", tags=["Screen options"])
def evidence_log(_user=Depends(allow("viewer","operator","admin"))):
    with transaction() as conn:
        return {"evidence": conn.execute(
            "SELECT id, source, outcome, keyboard_width_mm, height_mm, dial_angle, "
            "reading_delta, desk_code, screen_code, fit_id, batch_code, recorded_at "
            "FROM fit_evidence ORDER BY id DESC LIMIT 200"
        ).fetchall()}


@router.get("/surveys/{key}/screen-options", tags=["Screen options"])
def read_candidates(key: int, _user=Depends(allow())):
    with transaction() as conn:
        return {"options": candidates.list_for(conn,key)}


@router.post("/surveys/{key}/reserve", status_code=201, tags=["Installation"])
def reserve(key: int, body: FitEntry, user=Depends(allow("operator","admin"))):
    with transaction() as conn:
        return reservations.reserve(conn,key,body,user["id"])


@router.get("/installations/{key}", tags=["Installation"])
def fit(key: int, _user=Depends(allow())):
    with transaction() as conn:
        return installation.find(conn,key)


@router.post("/installations/{key}/verify", tags=["Installation"])
def verify(key: int, body: GridEntry, user=Depends(allow("admin"))):
    with transaction() as conn:
        saved = installation.observe(conn, key, body.points_dba, user["id"])
    # New evidence shifts estimates for desks still waiting for a board; their
    # lists are rebuilt now so nothing is placed on a pre-measurement basis.
    saved["rescored"] = installation.rescore_after_verification()
    return saved
