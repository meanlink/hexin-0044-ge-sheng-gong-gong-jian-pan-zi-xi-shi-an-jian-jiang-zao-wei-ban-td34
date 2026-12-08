CREATE TABLE quiet_fit_trials (
    code text PRIMARY KEY,
    keyboard_width_mm integer NOT NULL,
    height_mm integer NOT NULL,
    dial_angle double precision NOT NULL CHECK (dial_angle BETWEEN 0 AND 75),
    reading_delta double precision NOT NULL CHECK (reading_delta BETWEEN 0 AND 30)
);
CREATE TABLE sound_surveys (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    desk_code text NOT NULL REFERENCES study_desks(code),
    taken_by bigint NOT NULL REFERENCES users(id),
    baseline double precision[] NOT NULL CHECK (cardinality(baseline)=9),
    state text NOT NULL DEFAULT 'observed' CHECK (state IN ('observed','queued','scored','reserved','installed')),
    job_id bigint REFERENCES jobs(id)
);
CREATE UNIQUE INDEX once_per_desk ON sound_surveys(desk_code) WHERE state<>'installed';
