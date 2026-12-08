from core.errors import DomainError
from domain.candidates import rank


def run(conn, kind, payload):
    if kind != "rank-screens":
        raise DomainError(400, "Unsupported library acoustics task")
    return rank(conn, payload["survey_id"])
