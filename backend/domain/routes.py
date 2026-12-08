from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain import candidates, installation, power_grid, reservations, room, surveys
from domain.contracts import Code, DeskEntry, FitEntry, GridEntry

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
        return installation.observe(conn,key,body.points_dba,user["id"])
