-- Ranking evidence is an append-only, ordered log.  Every survey takes a
-- watermark when its ranking is requested, so a survey that is still waiting
-- for a board is always scored against exactly one version of the evidence
-- (never half of a backfill applied while its job was queued).
CREATE TABLE fit_evidence (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL CHECK (source IN ('trial', 'verification', 'backfill')),
    outcome text NOT NULL CHECK (outcome IN ('trial', 'installed', 'rejected')),
    keyboard_width_mm integer NOT NULL CHECK (keyboard_width_mm BETWEEN 180 AND 550),
    height_mm integer NOT NULL CHECK (height_mm BETWEEN 60 AND 500),
    dial_angle double precision NOT NULL CHECK (dial_angle BETWEEN 0 AND 75),
    reading_delta double precision NOT NULL CHECK (reading_delta BETWEEN -30 AND 30),
    desk_code text REFERENCES study_desks(code),
    screen_code text REFERENCES felt_screens(code),
    fit_id bigint,
    batch_code text,
    external_key text NOT NULL UNIQUE,
    recorded_at timestamptz NOT NULL DEFAULT now()
);

-- Ranked surveys remember the tallest evidence id they may use.
ALTER TABLE sound_surveys ADD COLUMN evidence_watermark bigint;

-- A signed fit keeps the board and angle that were fitted at that time.  The
-- physical dimensions are copied onto the reservation so later catalogue
-- edits can never change what the measurement refers to.
ALTER TABLE quiet_fits ADD COLUMN keyboard_width_mm integer;
ALTER TABLE quiet_fits ADD COLUMN height_mm integer;

UPDATE quiet_fits f
SET keyboard_width_mm = d.keyboard_width_mm,
    height_mm = s.height_mm
FROM sound_surveys survey, study_desks d, felt_screens s
WHERE survey.id = f.survey_id
  AND d.code = survey.desk_code
  AND s.code = f.screen_code;

CREATE TABLE evidence_batches (
    code text PRIMARY KEY CHECK (length(code) BETWEEN 3 AND 100),
    created_by bigint NOT NULL REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO fit_evidence(source, outcome, keyboard_width_mm, height_mm, dial_angle, reading_delta, external_key)
SELECT 'trial', 'trial', keyboard_width_mm, height_mm, dial_angle, reading_delta, 'trial:' || code
FROM quiet_fit_trials
ON CONFLICT (external_key) DO NOTHING;

INSERT INTO fit_evidence(
    source, outcome, keyboard_width_mm, height_mm, dial_angle, reading_delta,
    desk_code, screen_code, fit_id, external_key
)
SELECT 'verification',
       CASE f.status WHEN 'installed' THEN 'installed' ELSE 'rejected' END,
       f.keyboard_width_mm, f.height_mm, f.dial_angle,
       greatest(-30.0, least(30.0, f.actual_delta)),
       survey.desk_code, f.screen_code, f.id, 'fit:' || f.id
FROM quiet_fits f
JOIN sound_surveys survey ON survey.id = f.survey_id
WHERE f.observed IS NOT NULL
  AND f.actual_delta IS NOT NULL
  AND f.keyboard_width_mm IS NOT NULL
  AND f.height_mm IS NOT NULL
ON CONFLICT (external_key) DO NOTHING;

UPDATE sound_surveys
SET evidence_watermark = (SELECT coalesce(max(id), 0) FROM fit_evidence)
WHERE evidence_watermark IS NULL;
