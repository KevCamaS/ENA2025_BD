# ENA 2025: brechas de genero, etnicidad y territorio en el acceso a credito agropecuario

Proyecto de Big Data aplicado a microdatos de la Encuesta Nacional Agropecuaria 2025 del INEI. El objetivo es analizar brechas de acceso a credito agropecuario en Peru mediante una arquitectura cloud, escalable y consultable desde un dashboard web.

Repositorio: [KevCamaS/ENA2025_BD](https://github.com/KevCamaS/ENA2025_BD)

## Pregunta de investigacion

Las mujeres, los productores indigenas y los territorios rurales alejados tienen menor acceso a credito agropecuario en Peru?

## Objetivo general

Desarrollar una solucion cloud-first para integrar, analizar y visualizar microdatos agropecuarios de la ENA 2025, identificando brechas de acceso a credito por genero, etnicidad y territorio.

## Objetivos especificos

- Procesar microdatos de la ENA 2025 y consolidarlos en una tabla analitica de productores.
- Calcular indicadores poblacionales usando el factor de expansion muestral.
- Comparar el acceso a credito por genero, condicion indigena y region natural.
- Incorporar analisis geoespacial para identificar patrones territoriales.
- Publicar un dashboard interactivo en la nube.
- Implementar un asistente text-to-SQL para consultar datos reales en lenguaje natural.

## Hallazgo principal

La exclusion financiera del agro peruano es principalmente territorial. Aunque el analisis descriptivo muestra menor acceso de productores indigenas, el modelo multivariado indica que esta brecha se explica en gran parte por la concentracion territorial en la Sierra. La brecha de genero si persiste aun controlando por territorio, educacion y edad.

## Datos

- Fuente: Encuesta Nacional Agropecuaria 2025, INEI Peru.
- Unidad de analisis: productor agropecuario.
- Registros procesados: 41,164 productores.
- Poblacion representada: 2,509,862 productores agropecuarios.
- Tabla principal: `productores`.
- Variable de ponderacion: `factor_productor`.

Para porcentajes poblacionales se utiliza:

```sql
SUM(indicador_bin * factor_productor) / SUM(factor_productor) * 100
```

## Resultados clave

| Indicador | Valor poblacional |
| --- | ---: |
| Productores representados | 2,509,862 |
| Solicito credito | 10.64% |
| Obtuvo credito | 9.84% |
| Tiene seguro agropecuario | 1.11% |
| Tiene cuenta de ahorro | 29.34% |
| Recibio asistencia tecnica | 3.75% |

Brechas destacadas:

- Mujeres: menor probabilidad de solicitar credito frente a hombres.
- Sierra: menor acceso financiero frente a Costa y Selva.
- Etnicidad: la brecha descriptiva se reduce al controlar por territorio.
- I de Moran provincial: autocorrelacion espacial positiva y significativa.

## Arquitectura

```text
Google Colab
    |
    v
Supabase PostgreSQL + PostGIS
    |
    v
Streamlit Community Cloud
    |
    v
Dashboard interactivo + mapa provincial + asistente text-to-SQL
```

El proyecto esta disenado para ejecutarse en nube. El procesamiento se realizo en Google Colab, la base analitica se aloja en Supabase/PostgreSQL con PostGIS y la aplicacion se publica mediante Streamlit Community Cloud.

## Funcionalidades del dashboard

- Indicadores principales de inclusion financiera agropecuaria.
- Filtros por region natural, sexo y condicion indigena.
- Visualizacion de brechas por grupo.
- Mapa provincial de acceso a credito.
- Seccion metodologica para interpretar los resultados.
- Asistente IA text-to-SQL con validacion de seguridad.

El asistente solo permite consultas `SELECT` sobre la tabla `productores`, evitando operaciones destructivas como `INSERT`, `UPDATE`, `DELETE`, `DROP` o `ALTER`.

## Tecnologias utilizadas

- Python
- Pandas
- Streamlit
- Pydeck
- Supabase
- PostgreSQL
- PostGIS
- SQLAlchemy
- Groq API
- Google Colab
- GitHub

## Estructura del repositorio

```text
.
├── app.py
├── requirements.txt
├── README.md
├── SUPABASE_OPTIMIZACION.sql
├── diccionario_compacto.md
├── preguntas_evaluacion_llm.csv
├── productores_ena2025.parquet
├── secrets.example.toml
└── .gitignore
```

## Despliegue en Streamlit Cloud

1. Crear una aplicacion en Streamlit Community Cloud.
2. Seleccionar este repositorio y usar `app.py` como archivo principal.
3. Configurar los secrets de conexion.
4. Ejecutar el despliegue.

Formato de secrets:

```toml
[supabase]
db_url = "postgresql://postgres.poizgdbdacqqyajdbnpv:TU_PASSWORD@aws-1-us-west-1.pooler.supabase.com:5432/postgres"

[groq]
api_key = "gsk_TU_API_KEY"
```

## Optimizacion de Supabase

El archivo `SUPABASE_OPTIMIZACION.sql` crea indices y prepara la columna geografica `geom` con PostGIS para mejorar el rendimiento del dashboard.

Consultas de verificacion:

```sql
SELECT COUNT(*) FROM productores;
```

```sql
SELECT
  ROUND(SUM(factor_productor)::numeric, 0) AS productores_representados,
  ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct
FROM productores
WHERE factor_productor IS NOT NULL;
```

## Ejecucion local opcional

Aunque el enfoque principal es cloud, la aplicacion tambien puede ejecutarse localmente para pruebas:

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Licencia y uso

Este proyecto fue desarrollado con fines academicos y de investigacion aplicada en Big Data. Los microdatos utilizados provienen de una fuente publica del INEI.
