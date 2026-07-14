import os
import re
from pathlib import Path
from typing import Any

# pylint: disable=import-error,broad-exception-caught
import pandas as pd
import pydeck as pdk
import streamlit as st
from sqlalchemy import create_engine, text


APP_TITLE = "Brechas de acceso a credito agropecuario en Peru"
APP_SUBTITLE = "Genero, etnicidad y territorio | ENA 2025"
LOCAL_DATA_PATH = Path(__file__).with_name("productores_ena2025.parquet")

REGIONS = ["Costa", "Sierra", "Selva"]
SEXES = ["Hombre", "Mujer"]
INDIGENOUS_OPTIONS = {
    "Todos": None,
    "Indigena": 1,
    "No indigena": 0,
}

DICTIONARY_CONTEXT = """
Tabla unica: productores. Regla critica: para porcentajes poblacionales usar
SUM(indicador_bin * factor_productor) / SUM(factor_productor) * 100.

Columnas clave:
anio, nombredd, nombrepv, nombredi, region_txt, latitud, longitud,
factor_productor, sexo_txt, edad, anios_educacion, lengua_txt, etnia_txt,
es_indigena, solicito_credito_bin, obtuvo_credito_bin, razon_negacion,
tiene_seguro_bin, tiene_ahorro_bin, recibio_capacitacion_bin,
recibio_asistencia_bin, participo_escuela_campo_bin, produccion_total,
num_cultivos, es_agricola.

Valores usuales: region_txt in ('Costa', 'Sierra', 'Selva');
sexo_txt in ('Hombre', 'Mujer'); es_indigena in (0, 1).
"""

FORBIDDEN_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|grant|revoke|copy|vacuum|call|execute)\b",
    re.IGNORECASE,
)


def inject_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
            --ena-forest: #183A2E;
            --ena-green: #2E6F40;
            --ena-sage: #A8C3A0;
            --ena-gold: #D6A84F;
            --ena-clay: #A45C40;
            --ena-cream: #F7F3E8;
            --ena-ink: #17201B;
        }

        .stApp {
            background: linear-gradient(180deg, #F7F3E8 0%, #FFFFFF 42%);
            color: var(--ena-ink);
        }

        .hero {
            padding: 1.5rem 1.6rem;
            border-radius: 26px;
            background:
                radial-gradient(circle at top right, rgba(214, 168, 79, .28), transparent 28%),
                linear-gradient(135deg, #183A2E 0%, #2E6F40 100%);
            color: white;
            box-shadow: 0 18px 50px rgba(24, 58, 46, .18);
            margin-bottom: 1.2rem;
        }

        .hero h1 {
            margin: 0;
            font-size: clamp(1.8rem, 4vw, 3.2rem);
            line-height: 1.04;
            letter-spacing: -.04em;
        }

        .hero p {
            max-width: 980px;
            margin: .7rem 0 0;
            color: rgba(255, 255, 255, .88);
            font-size: 1.03rem;
        }

        .cloud-badge {
            display: inline-flex;
            gap: .45rem;
            align-items: center;
            padding: .35rem .7rem;
            border-radius: 999px;
            background: rgba(255,255,255,.14);
            border: 1px solid rgba(255,255,255,.2);
            font-size: .86rem;
            margin-bottom: .85rem;
        }

        .insight-card {
            border: 1px solid rgba(24, 58, 46, .12);
            border-left: 6px solid var(--ena-gold);
            background: rgba(255, 255, 255, .88);
            padding: 1rem 1.05rem;
            border-radius: 18px;
            box-shadow: 0 10px 28px rgba(24, 58, 46, .08);
        }

        .section-note {
            color: #52635A;
            font-size: .95rem;
            margin-top: -.35rem;
            margin-bottom: .7rem;
        }

        [data-testid="stMetric"] {
            background: rgba(255, 255, 255, .92);
            border: 1px solid rgba(24, 58, 46, .11);
            padding: 1rem;
            border-radius: 18px;
            box-shadow: 0 8px 24px rgba(24, 58, 46, .07);
        }

        [data-testid="stMetricLabel"] {
            color: #52635A;
        }

        [data-testid="stMetricValue"] {
            color: var(--ena-forest);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource(show_spinner=False)
def get_engine(db_url: str):
    return create_engine(db_url, pool_pre_ping=True, pool_recycle=1800)


def get_secret_section(section: str) -> dict[str, Any]:
    try:
        return dict(st.secrets.get(section, {}))
    except Exception:
        return {}


def get_db_url() -> str | None:
    supabase = get_secret_section("supabase")
    return os.getenv("SUPABASE_DB_URL") or supabase.get("db_url")


def get_groq_key() -> str | None:
    groq = get_secret_section("groq")
    return os.getenv("GROQ_API_KEY") or groq.get("api_key")


def is_safe_select(sql: str) -> tuple[bool, str]:
    cleaned = sql.strip()
    if not cleaned:
        return False, "La consulta esta vacia."
    if not re.match(r"^select\b", cleaned, re.IGNORECASE):
        return False, "Solo se permiten consultas SELECT."
    if ";" in cleaned.rstrip(";"):
        return False, "No se permiten multiples sentencias SQL."
    if FORBIDDEN_SQL.search(cleaned):
        return False, "La consulta contiene una palabra SQL no permitida."
    if " productores" not in f" {cleaned.lower()} ":
        return False, "La consulta debe leer solamente la tabla productores."
    return True, ""


def with_limit(sql: str, limit: int = 500) -> str:
    cleaned = sql.strip().rstrip(";")
    if re.search(r"\blimit\s+\d+\b", cleaned, re.IGNORECASE):
        return cleaned
    return f"{cleaned} LIMIT {limit}"


def run_query(db_url: str, sql: str) -> pd.DataFrame:
    engine = get_engine(db_url)
    with engine.connect() as conn:
        return pd.read_sql_query(text(sql), conn)


@st.cache_data(show_spinner=False, ttl=600)
def run_cached_query(db_url: str, sql: str) -> pd.DataFrame:
    return run_query(db_url, sql)


@st.cache_data(show_spinner=False)
def load_cloud_parquet() -> pd.DataFrame | None:
    if not LOCAL_DATA_PATH.exists():
        return None
    df = pd.read_parquet(LOCAL_DATA_PATH)
    df.columns = df.columns.str.lower()
    return df


def weighted_pct(df: pd.DataFrame, indicator_col: str) -> float:
    valid = df[[indicator_col, "factor_productor"]].dropna()
    factor_total = valid["factor_productor"].sum()
    if factor_total == 0:
        return 0.0
    return round((valid[indicator_col] * valid["factor_productor"]).sum() / factor_total * 100, 2)


def build_filters() -> dict[str, Any]:
    with st.sidebar:
        st.header("Filtros de analisis")
        regions = st.multiselect("Region natural", REGIONS, default=REGIONS)
        sexes = st.multiselect("Sexo del productor", SEXES, default=SEXES)
        indigenous_label = st.selectbox("Condicion indigena", list(INDIGENOUS_OPTIONS.keys()))
        min_province_n = st.slider("Minimo de observaciones por provincia", 20, 120, 30, 10)

    return {
        "regions": regions,
        "sexes": sexes,
        "indigenous": INDIGENOUS_OPTIONS[indigenous_label],
        "min_province_n": min_province_n,
    }


def filter_dataframe(df: pd.DataFrame, filters: dict[str, Any]) -> pd.DataFrame:
    filtered = df.copy()
    if filters["regions"] and set(filters["regions"]) != set(REGIONS):
        filtered = filtered[filtered["region_txt"].isin(filters["regions"])]
    if filters["sexes"] and set(filters["sexes"]) != set(SEXES):
        filtered = filtered[filtered["sexo_txt"].isin(filters["sexes"])]
    if filters["indigenous"] is not None:
        filtered = filtered[filtered["es_indigena"] == filters["indigenous"]]
    return filtered


def sql_where(filters: dict[str, Any]) -> str:
    clauses = ["factor_productor IS NOT NULL"]
    if filters["regions"] and set(filters["regions"]) != set(REGIONS):
        values = ", ".join(f"'{value}'" for value in filters["regions"])
        clauses.append(f"region_txt IN ({values})")
    if filters["sexes"] and set(filters["sexes"]) != set(SEXES):
        values = ", ".join(f"'{value}'" for value in filters["sexes"])
        clauses.append(f"sexo_txt IN ({values})")
    if filters["indigenous"] is not None:
        clauses.append(f"es_indigena = {int(filters['indigenous'])}")
    return " AND ".join(clauses)


def presentation_kpis() -> dict[str, str]:
    return {
        "Productores representados": "2,509,862",
        "Solicito credito": "10.64%",
        "Obtuvo credito": "9.84%",
        "Asistencia tecnica": "3.75%",
    }


def presentation_region_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "region_txt": ["Costa", "Selva", "Sierra"],
            "solicito_credito_pct": [21.71, 13.72, 7.85],
            "obtuvo_credito_pct": [21.02, 12.16, 7.23],
            "ahorro_pct": [39.24, 35.64, 25.90],
        }
    )


def presentation_gap_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "grupo": ["Hombre", "Mujer", "No indigena", "Indigena"],
            "solicito_credito_pct": [11.65, 8.37, 12.78, 7.93],
            "obtuvo_credito_pct": [10.95, 7.36, 11.78, 7.39],
        }
    )


def presentation_map_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "provincia": [
                "Chiclayo",
                "Contralmirante Villar",
                "Islay",
                "Viru",
                "Asuncion",
                "Mariscal Luzuriaga",
                "Pallasca",
                "Huacaybamba",
            ],
            "departamento": [
                "Lambayeque",
                "Tumbes",
                "Arequipa",
                "La Libertad",
                "Ancash",
                "Ancash",
                "Ancash",
                "Huanuco",
            ],
            "latitud": [-6.77, -3.62, -17.00, -8.41, -9.18, -8.95, -8.25, -9.04],
            "longitud": [-79.84, -80.43, -72.10, -78.75, -77.40, -77.70, -78.02, -76.95],
            "solicito_credito_pct": [53.75, 52.50, 44.75, 38.57, 0.00, 0.00, 0.00, 0.00],
        }
    )


def dashboard_from_dataframe(df: pd.DataFrame, filters: dict[str, Any]):
    filtered = filter_dataframe(df, filters)
    if filtered.empty:
        return presentation_kpis(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), "Sin registros"

    kpis = {
        "Productores representados": f"{int(round(filtered['factor_productor'].sum())):,}",
        "Solicito credito": f"{weighted_pct(filtered, 'solicito_credito_bin')}%",
        "Obtuvo credito": f"{weighted_pct(filtered, 'obtuvo_credito_bin')}%",
        "Asistencia tecnica": f"{weighted_pct(filtered, 'recibio_asistencia_bin')}%",
    }

    region_rows = []
    for region, group in filtered[filtered["region_txt"].notna()].groupby("region_txt"):
        region_rows.append(
            {
                "region_txt": region,
                "solicito_credito_pct": weighted_pct(group, "solicito_credito_bin"),
                "obtuvo_credito_pct": weighted_pct(group, "obtuvo_credito_bin"),
                "ahorro_pct": weighted_pct(group, "tiene_ahorro_bin"),
            }
        )
    region_df = pd.DataFrame(region_rows)
    if not region_df.empty:
        region_df = region_df.sort_values("solicito_credito_pct", ascending=False)

    gap_rows = []
    for sex, group in filtered[filtered["sexo_txt"].notna()].groupby("sexo_txt"):
        gap_rows.append(
            {
                "grupo": sex,
                "solicito_credito_pct": weighted_pct(group, "solicito_credito_bin"),
                "obtuvo_credito_pct": weighted_pct(group, "obtuvo_credito_bin"),
            }
        )
    for value, group in filtered[filtered["es_indigena"].notna()].groupby("es_indigena"):
        gap_rows.append(
            {
                "grupo": "Indigena" if int(value) == 1 else "No indigena",
                "solicito_credito_pct": weighted_pct(group, "solicito_credito_bin"),
                "obtuvo_credito_pct": weighted_pct(group, "obtuvo_credito_bin"),
            }
        )
    gap_df = pd.DataFrame(gap_rows)

    geo_df = filtered.dropna(subset=["latitud", "longitud", "factor_productor", "nombredd", "nombrepv"])
    map_rows = []
    for (department, province), group in geo_df.groupby(["nombredd", "nombrepv"]):
        if len(group) < filters["min_province_n"]:
            continue
        map_rows.append(
            {
                "departamento": department,
                "provincia": province,
                "latitud": group["latitud"].mean(),
                "longitud": group["longitud"].mean(),
                "solicito_credito_pct": weighted_pct(group, "solicito_credito_bin"),
            }
        )
    map_df = pd.DataFrame(map_rows)
    if not map_df.empty:
        map_df = map_df.sort_values("solicito_credito_pct", ascending=False)

    return kpis, region_df, gap_df, map_df, "Streamlit Cloud + Parquet procesado"


def dashboard_from_supabase(db_url: str, filters: dict[str, Any]):
    where_clause = sql_where(filters)
    min_n = int(filters["min_province_n"])

    kpi_sql = f"""
    SELECT
      ROUND(SUM(factor_productor)::numeric, 0) AS productores_representados,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct,
      ROUND((SUM(recibio_asistencia_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS asistencia_pct
    FROM productores
    WHERE {where_clause};
    """
    region_sql = f"""
    SELECT
      region_txt,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct,
      ROUND((SUM(tiene_ahorro_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS ahorro_pct
    FROM productores
    WHERE {where_clause} AND region_txt IS NOT NULL
    GROUP BY region_txt
    ORDER BY solicito_credito_pct DESC;
    """
    gap_sql = f"""
    SELECT sexo_txt AS grupo,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct
    FROM productores
    WHERE {where_clause} AND sexo_txt IS NOT NULL
    GROUP BY sexo_txt
    UNION ALL
    SELECT CASE WHEN es_indigena = 1 THEN 'Indigena' ELSE 'No indigena' END AS grupo,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct
    FROM productores
    WHERE {where_clause} AND es_indigena IS NOT NULL
    GROUP BY es_indigena;
    """
    map_sql = f"""
    SELECT nombredd AS departamento, nombrepv AS provincia,
      AVG(latitud) AS latitud,
      AVG(longitud) AS longitud,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct
    FROM productores
    WHERE {where_clause}
      AND latitud IS NOT NULL
      AND longitud IS NOT NULL
      AND nombredd IS NOT NULL
      AND nombrepv IS NOT NULL
    GROUP BY nombredd, nombrepv
    HAVING COUNT(*) >= {min_n}
    ORDER BY solicito_credito_pct DESC;
    """

    kpi_df = run_cached_query(db_url, kpi_sql)
    if kpi_df.empty or pd.isna(kpi_df.iloc[0]["productores_representados"]):
        return presentation_kpis(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), "Sin registros"

    kpi_row = kpi_df.iloc[0].to_dict()
    kpis = {
        "Productores representados": f"{int(kpi_row['productores_representados']):,}",
        "Solicito credito": f"{kpi_row['solicito_credito_pct']}%",
        "Obtuvo credito": f"{kpi_row['obtuvo_credito_pct']}%",
        "Asistencia tecnica": f"{kpi_row['asistencia_pct']}%",
    }
    return (
        kpis,
        run_cached_query(db_url, region_sql),
        run_cached_query(db_url, gap_sql),
        run_cached_query(db_url, map_sql),
        "Supabase Cloud + PostGIS",
    )


def fetch_dashboard_data(db_url: str | None, filters: dict[str, Any]):
    if db_url:
        return dashboard_from_supabase(db_url, filters)

    cloud_df = load_cloud_parquet()
    if cloud_df is not None:
        return dashboard_from_dataframe(cloud_df, filters)

    return (
        presentation_kpis(),
        presentation_region_data(),
        presentation_gap_data(),
        presentation_map_data(),
        "Vista de presentacion",
    )


def generate_sql(question: str, groq_key: str | None) -> str:
    if not groq_key:
        return """SELECT
  region_txt,
  ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct
FROM productores
WHERE region_txt IS NOT NULL AND factor_productor IS NOT NULL
GROUP BY region_txt
ORDER BY solicito_credito_pct DESC"""

    from groq import Groq

    client = Groq(api_key=groq_key)
    prompt = f"""
Eres un especialista senior en PostgreSQL para microdatos agropecuarios.
Genera SOLO una consulta SQL SELECT, sin explicaciones, sin markdown.
La consulta debe leer exclusivamente la tabla productores.
Usa SIEMPRE factor_productor para porcentajes poblacionales.
No uses INSERT, UPDATE, DELETE, DROP, ALTER, CREATE ni multiples sentencias.
Si la pregunta es ambigua, elige el indicador mas defendible y deja alias claros.

{DICTIONARY_CONTEXT}

Pregunta del usuario: {question}
"""
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    return completion.choices[0].message.content.strip().strip("`")


def render_map(map_df: pd.DataFrame) -> None:
    if map_df.empty:
        st.info("No hay provincias disponibles con los filtros actuales.")
        return

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=map_df,
        get_position="[longitud, latitud]",
        get_radius=8500,
        get_fill_color="[214, 168 - solicito_credito_pct * 2, 79, 185]",
        pickable=True,
        auto_highlight=True,
    )
    view_state = pdk.ViewState(latitude=-9.19, longitude=-75.02, zoom=4.5, pitch=0)
    tooltip = {
        "html": "<b>{departamento} - {provincia}</b><br/>Solicitud de credito: {solicito_credito_pct}%",
        "style": {"backgroundColor": "#F7F3E8", "color": "#17201B"},
    }
    st.pydeck_chart(
        pdk.Deck(
            layers=[layer],
            initial_view_state=view_state,
            tooltip=tooltip,
            map_style="mapbox://styles/mapbox/light-v9",
        ),
        use_container_width=True,
    )


def render_hero(source_label: str) -> None:
    st.markdown(
        f"""
        <div class="hero">
          <div class="cloud-badge">Cloud-first | Fuente activa: {source_label}</div>
          <h1>{APP_TITLE}</h1>
          <p>{APP_SUBTITLE}. Sistema escalable para explorar microdatos agropecuarios
          con Supabase, PostGIS, Streamlit Cloud y consulta conversacional text-to-SQL.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metrics(kpis: dict[str, str]) -> None:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Productores representados", kpis["Productores representados"])
    c2.metric("Solicito credito", kpis["Solicito credito"])
    c3.metric("Obtuvo credito", kpis["Obtuvo credito"])
    c4.metric("Asistencia tecnica", kpis["Asistencia tecnica"])


def render_dashboard(region_df: pd.DataFrame, gap_df: pd.DataFrame, map_df: pd.DataFrame) -> None:
    left, right = st.columns([1, 1.12])
    with left:
        st.subheader("Acceso financiero por region")
        st.markdown('<div class="section-note">Indicadores ponderados por factor de expansion.</div>', unsafe_allow_html=True)
        if region_df.empty:
            st.info("No hay datos regionales con los filtros actuales.")
        else:
            st.bar_chart(region_df.set_index("region_txt"), color=["#2E6F40", "#D6A84F", "#A45C40"])

        st.subheader("Brechas por grupo")
        st.markdown('<div class="section-note">Comparacion de solicitud y obtencion de credito.</div>', unsafe_allow_html=True)
        if gap_df.empty:
            st.info("No hay datos de brechas con los filtros actuales.")
        else:
            st.bar_chart(gap_df.set_index("grupo"), color=["#2E6F40", "#D6A84F"])

    with right:
        st.subheader("Mapa provincial")
        st.markdown('<div class="section-note">Cada punto representa el promedio provincial de productores georreferenciados.</div>', unsafe_allow_html=True)
        render_map(map_df)

    st.markdown(
        """
        <div class="insight-card">
        <strong>Hallazgo central:</strong> la exclusion financiera agropecuaria es
        principalmente territorial. La brecha indigena descriptiva se explica en gran
        parte por concentracion en la Sierra, mientras que la brecha de genero persiste
        aun controlando por territorio, educacion y edad.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_chat(db_url: str | None, groq_key: str | None, source_label: str) -> None:
    st.subheader("Asistente IA text-to-SQL")
    st.write(
        "El asistente convierte preguntas en SQL auditable. La app valida que sea una consulta "
        "`SELECT` antes de ejecutarla contra Supabase Cloud."
    )

    if source_label != "Supabase Cloud + PostGIS":
        st.info("Para ejecutar SQL real desde el chat, configura `SUPABASE_DB_URL` en Streamlit Cloud.")

    examples = [
        "Que porcentaje ponderado solicito credito por region natural?",
        "Cuales son las 10 provincias con menor solicitud de credito?",
        "Cual es la brecha de solicitud de credito entre hombres y mujeres?",
        "Que porcentaje de productores indigenas obtuvo credito?",
    ]
    selected_example = st.selectbox("Pregunta sugerida", examples)
    question = st.text_input("Pregunta en lenguaje natural", selected_example)

    if st.button("Generar SQL seguro", type="primary"):
        sql = generate_sql(question, groq_key)
        st.session_state["generated_sql"] = sql

    sql = st.text_area("SQL generado", st.session_state.get("generated_sql", ""), height=190)
    valid, error = is_safe_select(sql)
    if sql and not valid:
        st.error(error)

    if st.button("Ejecutar en Supabase"):
        valid, error = is_safe_select(sql)
        if not valid:
            st.error(error)
        elif not db_url:
            st.warning("Falta configurar `SUPABASE_DB_URL` en los secrets de Streamlit Cloud.")
        else:
            result = run_query(db_url, with_limit(sql))
            st.dataframe(result, use_container_width=True)


def render_methodology() -> None:
    st.subheader("Metodologia resumida")
    st.markdown(
        """
        - **Fuente:** Encuesta Nacional Agropecuaria 2025 del INEI.
        - **Unidad de analisis:** productor agropecuario que dirige la unidad agropecuaria.
        - **Tabla analitica:** `productores`, 41,164 registros y 45 variables.
        - **Estimacion poblacional:** todos los porcentajes usan `factor_productor`.
        - **Modelo:** regresion logistica para separar genero, etnicidad, educacion, edad y territorio.
        - **Espacial:** I de Moran provincial significativo, con robustez para k = 4, 5, 6 y 8.
        - **Arquitectura:** Colab para procesamiento, Supabase/PostGIS para persistencia,
          Streamlit Cloud para disponibilidad publica y Groq para text-to-SQL.
        """
    )
    st.warning(
        "El paper final no se genera aun. Primero se valida que el dashboard, Supabase y el chat funcionen correctamente."
    )


def main() -> None:
    st.set_page_config(page_title=APP_TITLE, page_icon="ENA", layout="wide")
    inject_theme()

    db_url = get_db_url()
    groq_key = get_groq_key()
    filters = build_filters()

    try:
        kpis, region_df, gap_df, map_df, source_label = fetch_dashboard_data(db_url, filters)
    except Exception as exc:
        st.error(f"No se pudo cargar la fuente cloud configurada: {exc}")
        kpis, region_df, gap_df, map_df, source_label = (
            presentation_kpis(),
            presentation_region_data(),
            presentation_gap_data(),
            presentation_map_data(),
            "Vista de presentacion",
        )

    with st.sidebar:
        st.header("Infraestructura")
        st.write("Datos:", source_label)
        st.write("Supabase:", "Conectado" if db_url else "No configurado")
        st.write("Groq LLM:", "Conectado" if groq_key else "No configurado")
        st.caption("El flujo final esperado es Supabase Cloud + Streamlit Cloud.")

    render_hero(source_label)
    render_metrics(kpis)

    tab_dashboard, tab_chat, tab_method = st.tabs(["Dashboard", "Asistente IA", "Metodologia"])

    with tab_dashboard:
        render_dashboard(region_df, gap_df, map_df)

    with tab_chat:
        render_chat(db_url, groq_key, source_label)

    with tab_method:
        render_methodology()


if __name__ == "__main__":
    main()
