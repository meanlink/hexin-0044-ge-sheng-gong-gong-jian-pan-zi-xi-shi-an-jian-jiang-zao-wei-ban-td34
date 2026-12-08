from math import cos, radians


ANGLES = (0, 30, 60)


def check(desk, screen, angle):
    clearance = desk["rear_clearance_mm"] - screen["base_depth_mm"] / cos(radians(angle))
    projected_width = screen["width_mm"] * cos(radians(angle))
    if clearance < 35:
        return clearance, "rear_vent_clearance"
    if projected_width < desk["keyboard_width_mm"]:
        return clearance, "insufficient_keyboard_coverage"
    return clearance, None
