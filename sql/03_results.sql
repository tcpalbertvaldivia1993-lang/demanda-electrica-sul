-- Model predictions (Phase 5), used for the residual analysis (Phase 6).
CREATE TABLE IF NOT EXISTS predictions (
    stage      TEXT NOT NULL CHECK (stage IN ('selection', 'final')),
    model      TEXT NOT NULL,
    date       DATE NOT NULL,
    split      TEXT NOT NULL,   -- selection: train/val | final: fit/test
    approach   TEXT NOT NULL CHECK (approach IN ('baseline', 'explain', 'forecast')),
    actual_mw  DOUBLE PRECISION NOT NULL,
    pred_mw    DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (stage, model, date)
);
