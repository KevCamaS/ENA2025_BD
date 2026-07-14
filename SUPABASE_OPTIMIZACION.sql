-- Optimizacion cloud para dashboard ENA 2025
-- Ejecutar en Supabase SQL Editor.
-- No elimina datos. Solo crea extension, geometria e indices si faltan.

CREATE EXTENSION IF NOT EXISTS postgis;

ALTER TABLE productores
ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326);

UPDATE productores
SET geom = ST_SetSRID(ST_MakePoint(longitud, latitud), 4326)
WHERE geom IS NULL
  AND latitud IS NOT NULL
  AND longitud IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_productores_region_txt
ON productores (region_txt);

CREATE INDEX IF NOT EXISTS idx_productores_sexo_txt
ON productores (sexo_txt);

CREATE INDEX IF NOT EXISTS idx_productores_es_indigena
ON productores (es_indigena);

CREATE INDEX IF NOT EXISTS idx_productores_departamento_provincia
ON productores (nombredd, nombrepv);

CREATE INDEX IF NOT EXISTS idx_productores_geom
ON productores USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_productores_factor_credito
ON productores (factor_productor, solicito_credito_bin, obtuvo_credito_bin);

ANALYZE productores;

-- Verificaciones rapidas esperadas:
SELECT COUNT(*) AS filas_productores FROM productores;

SELECT
  ROUND(SUM(factor_productor)::numeric, 0) AS productores_representados,
  ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
  ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct
FROM productores
WHERE factor_productor IS NOT NULL;
