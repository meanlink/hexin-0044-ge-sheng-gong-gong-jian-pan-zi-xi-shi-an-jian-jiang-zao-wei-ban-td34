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
