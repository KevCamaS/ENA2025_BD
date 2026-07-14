# Diccionario de la tabla `productores` (ENA 2025)

Tabla única en PostgreSQL/Supabase. 41,164 filas (productores agropecuarios).

**Regla crítica:** para cualquier porcentaje poblacional usar ponderación:
`SUM(indicador_bin * factor_productor) / SUM(factor_productor) * 100`

| Columna | Tipo | Descripción |
|---------|------|-------------|
| `anio` | Int64 | Año de la encuesta (2025) |
| `ccdd` | float64 | Código de departamento |
| `nombredd` | object | Nombre del departamento |
| `ccpp` | float64 | Código de provincia |
| `nombrepv` | object | Nombre de la provincia |
| `ccdi` | float64 | Código de distrito |
| `nombredi` | object | Nombre del distrito |
| `nsegm` | Int64 | Número de segmento muestral |
| `id_prod` | Int64 | Identificador del productor |
| `ua` | Int64 | Número de unidad agropecuaria |
| `region` | int64 | Región natural (1=Costa, 2=Sierra, 3=Selva) |
| `region_txt` | object | Región natural en texto: Costa, Sierra, Selva |
| `latitud` | float64 | Latitud del segmento (WGS84) |
| `longitud` | float64 | Longitud del segmento (WGS84) |
| `factor_productor` | float64 | Factor de expansión muestral. USAR SIEMPRE para porcentajes poblacionales |
| `codigo` | int64 | Tipo de productor (1=persona natural, 2=empresa) |
| `sexo` | float64 | Sexo del productor (1=Hombre, 2=Mujer) |
| `sexo_txt` | object | Sexo en texto: Hombre, Mujer |
| `edad` | float64 | Edad del productor en años |
| `nivel_educativo` | float64 | Nivel educativo (1=Sin nivel ... 10=Sup. univ. completa) |
| `educacion_txt` | object | Nivel educativo en texto |
| `anios_educacion` | float64 | Años de educación aproximados (0 a 17) |
| `lengua_materna` | float64 | Lengua aprendida en la niñez (1=Quechua, 2=Aymara, 3=Otra nativa, 4=Castellano, 5=Portugués, 6=Otra extranjera, 7=Sordomudo) |
| `lengua_txt` | object | Lengua materna en texto |
| `etnia` | float64 | Autoidentificación étnica (1=Quechua, 2=Aymara, 3=Nativo Amazonía, 4=Afroperuano, 5=Blanco, 6=Mestizo, 7=Otro, 8=No sabe) |
| `etnia_txt` | object | Etnia en texto |
| `es_indigena` | int64 | 1 si lengua nativa O autoidentificación indígena, 0 si no |
| `solicito_credito` | float64 | ¿Solicitó crédito? (1=Sí, 2=No) |
| `solicito_credito_bin` | float64 | 1 si solicitó crédito, 0 si no. USAR ESTA para cálculos |
| `obtuvo_credito` | float64 | ¿Obtuvo el crédito solicitado? (1=Sí, 2=No) |
| `obtuvo_credito_bin` | float64 | 1 si obtuvo crédito, 0 si no |
| `razon_negacion` | float64 | Razón de negación (1=Falta garantía, 2=Incumplimiento previo, 3=Sin título de propiedad, 4=Actividad de alto riesgo, 5=Otra) |
| `tiene_seguro` | float64 | ¿Tiene seguro agropecuario? (1=Sí, 2=No) |
| `tiene_seguro_bin` | float64 | 1 si tiene seguro agropecuario, 0 si no |
| `tiene_ahorro` | float64 | ¿Tiene cuenta de ahorro? (1=Sí, 2=No) |
| `tiene_ahorro_bin` | float64 | 1 si tiene cuenta de ahorro, 0 si no |
| `recibio_capacitacion` | float64 | ¿Recibió capacitación en 3 años? (1=Sí, 2=No) |
| `recibio_capacitacion_bin` | float64 | 1 si recibió capacitación, 0 si no |
| `recibio_asistencia` | float64 | ¿Recibió asistencia técnica en 3 años? (1=Sí, 2=No) |
| `recibio_asistencia_bin` | float64 | 1 si recibió asistencia técnica, 0 si no |
| `participo_escuela_campo` | float64 | ¿Participó en escuela de campo? (1=Sí, 2=No) |
| `participo_escuela_campo_bin` | float64 | 1 si participó en escuela de campo, 0 si no |
| `produccion_total` | float64 | Producción agrícola total del productor (solo agrícolas) |
| `num_cultivos` | float64 | Número de cultivos distintos cosechados |
| `es_agricola` | int64 | 1 si tiene producción agrícola registrada, 0 si es solo pecuario |
| `geom` | geometry | Punto geográfico PostGIS (SRID 4326), solo en Supabase |