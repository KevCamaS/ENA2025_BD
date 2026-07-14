# ENA 2025: brechas de genero, etnicidad y territorio en el acceso a credito agropecuario

Proyecto de Big Data aplicado a microdatos de la Encuesta Nacional Agropecuaria 2025 del INEI.

## Objetivo

Construir un sistema cloud-first, escalable y disponible por link publico para analizar si mujeres, productores indigenas y territorios rurales alejados tienen menor acceso a credito agropecuario en Peru. El producto combina:

- ETL ejecutado en Google Colab.
- Base cloud en Supabase/PostgreSQL con PostGIS.
- Dashboard publico en Streamlit Community Cloud.
- Chat text-to-SQL para consultar datos reales mediante lenguaje natural.
- Validacion cloud reproducible desde Colab.

## Hallazgo central

La exclusion financiera del agro peruano es principalmente territorial, no etnica. El descriptivo muestra menor acceso de productores indigenas, pero el modelo logistico indica que esa brecha se explica en gran medida por concentracion territorial en la Sierra. La brecha de genero si persiste al controlar por territorio.

## Arquitectura cloud-first

```text
Google Colab -> Supabase/PostgreSQL + PostGIS -> GitHub -> Streamlit Cloud
                                                        |
                                                        v
                                     Dashboard dinamico + mapa + chat text-to-SQL
```

La app esta pensada para operar desde Supabase Cloud. No depende del hardware local: el procesamiento historico se realizo en Colab, la persistencia vive en Supabase, la publicacion se hace en Streamlit Cloud y las consultas del usuario se ejecutan como agregados SQL. El chat valida que solo se ejecuten sentencias `SELECT`.

## Archivos principales

- `app.py`: dashboard Streamlit cloud-first con filtros, mapa, Supabase y chat SQL seguro.
- `requirements.txt`: dependencias para Streamlit Cloud.
- `secrets.example.toml`: plantilla de credenciales, no subir credenciales reales.
- `SUPABASE_OPTIMIZACION.sql`: indices y verificaciones para Supabase.
- `GUIA_CLOUD_90_MIN.md`: pasos para culminar despliegue en 90 minutos.
- `COLAB_VALIDACION_CLOUD.md`: celdas listas para validar desde Google Colab.
- `CONTEXTO_PROYECTO_ENA2025.md`: contexto metodologico completo.
- `diccionario_compacto.md`: diccionario de la tabla `productores`.
- `OBJETIVOS_Y_DEFENSA.md`: objetivos y defensa del proyecto.
- `preguntas_evaluacion_llm.csv`: banco de preguntas para evaluar text-to-SQL.

## Ejecucion recomendada

La ejecucion final es cloud:

1. Supabase almacena la tabla `productores`.
2. GitHub contiene el codigo.
3. Streamlit Cloud instala `requirements.txt`.
4. Streamlit Cloud recibe secrets y consulta Supabase.
5. Colab se usa para validaciones y ejecuciones tecnicas reproducibles.

La app conserva una vista de presentacion si faltan secrets, pero el flujo final esperado es Supabase Cloud + PostGIS.

## Secrets requeridos

En Streamlit Cloud, pegar este contenido en `Settings > Secrets`:

```toml
[supabase]
db_url = "postgresql://postgres.poizgdbdacqqyajdbnpv:TU_PASSWORD@aws-1-us-west-1.pooler.supabase.com:5432/postgres"

[groq]
api_key = "gsk_TU_API_KEY"
```

## Deploy publico por link

1. Crear un repositorio en GitHub.
2. Subir los archivos del repo a GitHub.
3. Entrar a Streamlit Community Cloud: `https://share.streamlit.io`.
4. Seleccionar el repo, branch principal y archivo `app.py`.
5. Configurar los secrets de Supabase y Groq.
6. Presionar Deploy.
7. Compartir el link generado por Streamlit.

## Paper

El paper final queda pendiente hasta validar que el dashboard, Supabase y el chat funcionen correctamente. Cuando el producto este operativo, se genera el manuscrito final usando los resultados y la arquitectura ya estabilizada.

## Frase corta para presentacion

Este proyecto demuestra una arquitectura Big Data escalable para microdatos agropecuarios: procesa 30 archivos de ENA 2025, consolida una tabla analitica en Supabase/PostGIS, visualiza brechas territoriales y financieras en Streamlit, y agrega un asistente text-to-SQL que consulta datos reales con controles de seguridad.
