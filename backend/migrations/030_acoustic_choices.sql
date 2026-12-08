CREATE TABLE acoustic_candidates (
    survey_id bigint NOT NULL REFERENCES sound_surveys(id),
    screen_code text NOT NULL REFERENCES felt_screens(code),
    dial_angle smallint NOT NULL CHECK (dial_angle IN (0,30,60)),
    predicted_delta double precision CHECK (predicted_delta BETWEEN 0 AND 30),
    clearance_mm double precision NOT NULL,
    conflict text,
    PRIMARY KEY(survey_id,screen_code,dial_angle),
    CHECK ((predicted_delta IS NULL) = (conflict IS NOT NULL))
);
