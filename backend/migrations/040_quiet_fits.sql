CREATE TABLE quiet_fits (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    survey_id bigint NOT NULL,
    screen_code text NOT NULL,
    dial_angle smallint NOT NULL,
    fitter bigint NOT NULL REFERENCES users(id),
    status text NOT NULL DEFAULT 'reserved' CHECK (status IN ('reserved','rejected','installed')),
    observed double precision[] CHECK (cardinality(observed)=9),
    witnessed_by bigint REFERENCES users(id),
    actual_delta double precision,
    FOREIGN KEY(survey_id,screen_code,dial_angle) REFERENCES acoustic_candidates(survey_id,screen_code,dial_angle),
    CHECK ((status='reserved')=(witnessed_by IS NULL)),
    CHECK (witnessed_by IS NULL OR witnessed_by<>fitter)
);
CREATE UNIQUE INDEX once_per_screen ON quiet_fits(screen_code) WHERE status IN ('reserved','installed');
CREATE UNIQUE INDEX one_installed_per_survey ON quiet_fits(survey_id) WHERE status IN ('reserved','installed');
