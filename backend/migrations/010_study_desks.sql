CREATE TABLE study_desks (
    code text PRIMARY KEY,
    room text NOT NULL,
    rear_clearance_mm integer NOT NULL CHECK (rear_clearance_mm BETWEEN 40 AND 500),
    keyboard_width_mm integer NOT NULL CHECK(keyboard_width_mm BETWEEN 180 AND 550)
);
CREATE TABLE felt_screens (
    code text PRIMARY KEY,
    serial text NOT NULL UNIQUE,
    base_depth_mm integer NOT NULL CHECK(base_depth_mm BETWEEN 20 AND 250),
    width_mm integer NOT NULL CHECK(width_mm BETWEEN 250 AND 600),
    height_mm integer NOT NULL CHECK(height_mm BETWEEN 60 AND 500)
);
