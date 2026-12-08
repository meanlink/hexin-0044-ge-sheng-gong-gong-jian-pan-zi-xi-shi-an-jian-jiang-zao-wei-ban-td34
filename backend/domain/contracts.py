from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9-]{3,18}$")]
Grid = Annotated[list[Annotated[float, Field(ge=20, le=90, allow_inf_nan=False)]], Field(min_length=9, max_length=9)]


class DeskEntry(BaseModel):
    code: Code
    room: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=70)]
    rear_clearance_mm: Annotated[int, Field(ge=40, le=500)]
    keyboard_width_mm: Annotated[int, Field(ge=180, le=550)]


class GridEntry(BaseModel):
    points_dba: Grid


class FitEntry(BaseModel):
    screen_code: Code
    dial_angle: Literal[0, 30, 60]


BatchCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9._-]{3,100}$")]


class EvidenceEntry(BaseModel):
    key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    outcome: Literal["trial", "installed", "rejected"]
    keyboard_width_mm: Annotated[int, Field(ge=180, le=550)]
    height_mm: Annotated[int, Field(ge=60, le=500)]
    dial_angle: Annotated[float, Field(ge=0, le=75, allow_inf_nan=False)]
    reading_delta: Annotated[float, Field(ge=-30, le=30, allow_inf_nan=False)]
    desk_code: Code | None = None
    screen_code: Code | None = None


class BackfillBatch(BaseModel):
    batch_code: BatchCode
    entries: Annotated[list[EvidenceEntry], Field(min_length=1, max_length=500)]


class BatchRank(BaseModel):
    survey_ids: Annotated[list[Annotated[int, Field(ge=1)]], Field(min_length=1, max_length=100)]

