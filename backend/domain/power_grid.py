from math import log10
from statistics import mean


def exterior(points):
    rear_row = points[6:]
    return 10 * log10(mean(10 ** (value / 10) for value in rear_row))


def read_grid(points):
    return {"points_dba": points, "rear_energy_average_dba": round(exterior(points), 4)}
