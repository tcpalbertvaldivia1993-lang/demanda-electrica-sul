-- Predicciones de los modelos (Fase 5), para el análisis de residuos (Fase 6).
CREATE TABLE IF NOT EXISTS predicciones (
    etapa     TEXT NOT NULL CHECK (etapa IN ('seleccion', 'final')),
    modelo    TEXT NOT NULL,
    fecha     DATE NOT NULL,
    conjunto  TEXT NOT NULL,   -- seleccion: train/val | final: ajuste/test
    enfoque   TEXT NOT NULL CHECK (enfoque IN ('baseline', 'explicar', 'pronosticar')),
    real_mw   DOUBLE PRECISION NOT NULL,
    pred_mw   DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (etapa, modelo, fecha)
);
