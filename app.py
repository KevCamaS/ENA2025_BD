import html
import json
import os
import re
from pathlib import Path
from typing import Any

# pylint: disable=import-error,broad-exception-caught
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import pydeck as pdk
import requests
import streamlit as st
import streamlit.components.v1 as components
from sqlalchemy import create_engine, text


PAPER_TITLE = (
    "Brechas de genero, etnicidad y territorio en el acceso a credito agropecuario "
    "en Peru: un enfoque geoespacial con IA (ENA 2025)"
)
LOCAL_DATA_PATH = Path(__file__).with_name("productores_ena2025.parquet")
PERU_DEPARTMENTS_GEOJSON_URL = (
    "https://raw.githubusercontent.com/juaneladio/peru-geojson/master/"
    "peru_departamental_simple.geojson"
)
INEI_CATALOG_URL = "https://www.inei.gob.pe/media/difusion/apps/#p=1"

REGIONS = ["Costa", "Sierra", "Selva"]
SEXES = ["Hombre", "Mujer"]
INDIGENOUS_OPTIONS = {"Todos": None, "Indigena": 1, "No indigena": 0}

PALETTE = {
    "forest": "#0F2A20",
    "forest_2": "#183A2E",
    "green": "#2E6F40",
    "sage": "#A8C3A0",
    "gold": "#D6A84F",
    "clay": "#A45C40",
    "cream": "#F7F3E8",
    "ink": "#17201B",
    "muted": "#8EA197",
    "card": "rgba(255, 255, 255, .08)",
}

INDICATOR_LABELS = {
    "solicito_credito_pct": "Solicito credito",
    "obtuvo_credito_pct": "Obtuvo credito",
    "ahorro_pct": "Cuenta de ahorro",
    "seguro_pct": "Seguro agropecuario",
    "asistencia_pct": "Asistencia tecnica",
}

DICTIONARY_CONTEXT = """
Tabla unica: productores.
Regla critica: para porcentajes poblacionales usar:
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


def inject_theme(theme_mode: str = "Oscuro") -> None:
    st.markdown(
        """
        <style>
        :root {
            --forest: #0F2A20;
            --forest-2: #183A2E;
            --green: #2E6F40;
            --sage: #A8C3A0;
            --gold: #D6A84F;
            --clay: #A45C40;
            --cream: #F7F3E8;
            --ink: #17201B;
            --muted: #8EA197;
        }

        .stApp {
            background:
                radial-gradient(circle at 10% 8%, rgba(214, 168, 79, .22), transparent 26%),
                radial-gradient(circle at 92% 4%, rgba(46, 111, 64, .28), transparent 28%),
                linear-gradient(180deg, #081611 0%, #0F2A20 48%, #10251D 100%);
            color: var(--cream);
        }

        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, rgba(15, 42, 32, .98), rgba(24, 58, 46, .98));
            border-right: 1px solid rgba(247, 243, 232, .12);
        }

        section[data-testid="stSidebar"] * {
            color: #F7F3E8;
        }

        .block-container {
            padding-top: 1.2rem;
            max-width: 1380px;
        }

        .hero {
            padding: clamp(1.2rem, 3vw, 2.2rem);
            border-radius: 30px;
            background:
                linear-gradient(135deg, rgba(15, 42, 32, .96), rgba(46, 111, 64, .88)),
                radial-gradient(circle at top right, rgba(214, 168, 79, .35), transparent 35%);
            color: #F7F3E8;
            border: 1px solid rgba(247, 243, 232, .16);
            box-shadow: 0 24px 70px rgba(0, 0, 0, .28);
            margin-bottom: 1.1rem;
        }

        .hero h1 {
            font-size: clamp(1.65rem, 4vw, 3.5rem);
            line-height: 1.03;
            letter-spacing: -.045em;
            margin: .2rem 0 .75rem;
        }

        .hero p {
            font-size: 1.05rem;
            max-width: 980px;
            color: rgba(247, 243, 232, .86);
            margin-bottom: 0;
        }

        .badge-row {
            display: flex;
            flex-wrap: wrap;
            gap: .55rem;
            margin-bottom: .85rem;
        }

        .badge {
            display: inline-flex;
            align-items: center;
            padding: .42rem .74rem;
            border-radius: 999px;
            background: rgba(247, 243, 232, .10);
            border: 1px solid rgba(247, 243, 232, .18);
            color: rgba(247, 243, 232, .92);
            font-size: .83rem;
        }

        .kpi-card {
            min-height: 138px;
            padding: 1rem;
            border-radius: 22px;
            background:
                linear-gradient(180deg, rgba(255, 255, 255, .12), rgba(255, 255, 255, .06));
            border: 1px solid rgba(247, 243, 232, .14);
            box-shadow: 0 16px 40px rgba(0, 0, 0, .18);
        }

        .kpi-label {
            color: rgba(247, 243, 232, .72);
            font-size: .84rem;
            margin-bottom: .55rem;
        }

        .kpi-value {
            color: #FFFFFF;
            font-weight: 800;
            font-size: clamp(1.45rem, 2.6vw, 2.25rem);
            letter-spacing: -.035em;
        }

        .kpi-help {
            color: rgba(247, 243, 232, .56);
            font-size: .76rem;
            margin-top: .4rem;
        }

        .panel {
            padding: 1.05rem;
            border-radius: 24px;
            background: rgba(255, 255, 255, .08);
            border: 1px solid rgba(247, 243, 232, .12);
            box-shadow: 0 18px 46px rgba(0, 0, 0, .18);
        }

        .insight-card {
            border: 1px solid rgba(214, 168, 79, .38);
            border-left: 7px solid #D6A84F;
            background: linear-gradient(135deg, rgba(214, 168, 79, .16), rgba(255, 255, 255, .08));
            padding: 1.1rem 1.2rem;
            border-radius: 22px;
            margin: 1rem 0;
            color: #F7F3E8;
        }

        .answer-card {
            border: 1px solid rgba(168, 195, 160, .35);
            background: linear-gradient(135deg, rgba(168, 195, 160, .16), rgba(255, 255, 255, .07));
            border-radius: 22px;
            padding: 1.1rem 1.2rem;
            color: #F7F3E8;
            margin-top: 1rem;
        }

        .section-note {
            color: rgba(247, 243, 232, .66);
            font-size: .93rem;
            margin-top: -.25rem;
            margin-bottom: .8rem;
        }

        .stTabs [data-baseweb="tab-list"] {
            gap: .4rem;
        }

        .stTabs [data-baseweb="tab"] {
            background: rgba(255, 255, 255, .08);
            border-radius: 999px;
            padding: .45rem 1rem;
            color: #F7F3E8;
        }

        div[data-testid="stDataFrame"] {
            border-radius: 18px;
            overflow: hidden;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    if theme_mode == "Claro":
        st.markdown(
            """
            <style>
            .stApp {
                background:
                    radial-gradient(circle at 10% 8%, rgba(214, 168, 79, .22), transparent 24%),
                    radial-gradient(circle at 92% 2%, rgba(46, 111, 64, .16), transparent 30%),
                    linear-gradient(180deg, #F7F3E8 0%, #EDF3EA 46%, #FFFFFF 100%);
                color: #17201B;
            }

            section[data-testid="stSidebar"] {
                background: linear-gradient(180deg, #F7F3E8, #EDF3EA);
                border-right: 1px solid rgba(24, 58, 46, .16);
            }

            section[data-testid="stSidebar"] * {
                color: #17201B;
            }

            .hero {
                background:
                    linear-gradient(135deg, rgba(255, 255, 255, .92), rgba(237, 243, 234, .90)),
                    radial-gradient(circle at top right, rgba(214, 168, 79, .22), transparent 35%);
                color: #17201B;
                border: 1px solid rgba(24, 58, 46, .16);
                box-shadow: 0 24px 70px rgba(24, 58, 46, .14);
            }

            .hero p,
            .section-note,
            .kpi-label,
            .kpi-help {
                color: rgba(23, 32, 27, .70);
            }

            .badge,
            .kpi-card,
            .panel,
            .answer-card,
            .insight-card {
                background: rgba(255, 255, 255, .76);
                color: #17201B;
                border-color: rgba(24, 58, 46, .14);
                box-shadow: 0 18px 42px rgba(24, 58, 46, .10);
            }

            .badge,
            .kpi-value {
                color: #17201B;
            }

            .stTabs [data-baseweb="tab"],
            div[role="radiogroup"] label {
                color: #17201B;
            }
            </style>
            """,
            unsafe_allow_html=True,
        )


def plotly_layout(fig: go.Figure, height: int = 410) -> go.Figure:
    theme_mode = st.session_state.get("theme_mode", "Oscuro")
    is_light = theme_mode == "Claro"
    fig.update_layout(
        template="plotly_white" if is_light else "plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#17201B" if is_light else "#F7F3E8", "family": "Inter, Segoe UI, sans-serif"},
        height=height,
        margin={"l": 10, "r": 18, "t": 34, "b": 10},
        legend_title_text="",
        hoverlabel={"bgcolor": "#F7F3E8", "font_color": "#17201B"},
    )
    grid = "rgba(24,58,46,.12)" if is_light else "rgba(247,243,232,.10)"
    fig.update_xaxes(gridcolor=grid, zerolinecolor=grid)
    fig.update_yaxes(gridcolor=grid)
    return fig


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
        return False, "La consulta contiene una operacion no permitida."
    if " productores" not in f" {cleaned.lower()} ":
        return False, "La consulta debe leer exclusivamente la tabla productores."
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


@st.cache_data(show_spinner=False, ttl=24 * 60 * 60)
def load_department_boundaries() -> dict[str, Any] | None:
    try:
        response = requests.get(PERU_DEPARTMENTS_GEOJSON_URL, timeout=8)
        response.raise_for_status()
        return response.json()
    except Exception:
        return None


def weighted_pct(df: pd.DataFrame, indicator_col: str) -> float:
    valid = df[[indicator_col, "factor_productor"]].dropna()
    factor_total = valid["factor_productor"].sum()
    if factor_total == 0:
        return 0.0
    return round((valid[indicator_col] * valid["factor_productor"]).sum() / factor_total * 100, 2)


def build_filters() -> dict[str, Any]:
    with st.sidebar:
        st.markdown("### Exploracion")
        regions = st.multiselect("Region natural", REGIONS, default=REGIONS)
        sexes = st.multiselect("Sexo del productor", SEXES, default=SEXES)
        indigenous_label = st.selectbox("Condicion indigena", list(INDIGENOUS_OPTIONS.keys()))
        min_province_n = st.slider(
            "Confiabilidad provincial minima",
            20,
            120,
            30,
            10,
            help="Oculta provincias con pocas observaciones para evitar porcentajes inestables.",
        )
        default_map_theme = st.session_state.get("theme_mode", "Oscuro")
        map_theme = st.radio(
            "Estilo del mapa",
            ["Oscuro", "Claro"],
            horizontal=True,
            index=0 if default_map_theme == "Oscuro" else 1,
        )

    return {
        "regions": regions,
        "sexes": sexes,
        "indigenous": INDIGENOUS_OPTIONS[indigenous_label],
        "min_province_n": min_province_n,
        "map_theme": map_theme,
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


def classify_gap(access_pct: float) -> str:
    if access_pct < 8:
        return "Brecha critica"
    if access_pct < 15:
        return "Brecha alta"
    if access_pct < 25:
        return "Brecha moderada"
    return "Mayor inclusion"


def gap_color(label: str) -> list[int]:
    colors = {
        "Brecha critica": [164, 92, 64, 220],
        "Brecha alta": [214, 168, 79, 215],
        "Brecha moderada": [168, 195, 160, 205],
        "Mayor inclusion": [46, 111, 64, 220],
    }
    return colors.get(label, [214, 168, 79, 210])


def add_gap_columns(map_df: pd.DataFrame) -> pd.DataFrame:
    if map_df.empty:
        return map_df
    enriched = map_df.copy()
    enriched["nivel_brecha"] = enriched["solicito_credito_pct"].apply(classify_gap)
    enriched["color"] = enriched["nivel_brecha"].apply(gap_color)
    enriched["solicitud_credito"] = enriched["solicito_credito_pct"].map(lambda value: f"{value:.2f}%")
    return enriched


def presentation_kpis() -> dict[str, str]:
    return {
        "Productores representados": "2,509,862",
        "Solicito credito": "10.64%",
        "Obtuvo credito": "9.84%",
        "Cuenta de ahorro": "29.34%",
        "Seguro agropecuario": "1.11%",
        "Asistencia tecnica": "3.75%",
    }


def presentation_region_data() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "region_txt": ["Costa", "Selva", "Sierra"],
            "solicito_credito_pct": [21.71, 13.72, 7.85],
            "obtuvo_credito_pct": [21.02, 12.16, 7.23],
            "ahorro_pct": [39.24, 35.64, 25.90],
            "seguro_pct": [1.40, 1.26, 0.83],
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
    return add_gap_columns(
        pd.DataFrame(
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
    )


def dashboard_from_dataframe(df: pd.DataFrame, filters: dict[str, Any]):
    filtered = filter_dataframe(df, filters)
    if filtered.empty:
        return presentation_kpis(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), "Sin registros"

    kpis = {
        "Productores representados": f"{int(round(filtered['factor_productor'].sum())):,}",
        "Solicito credito": f"{weighted_pct(filtered, 'solicito_credito_bin')}%",
        "Obtuvo credito": f"{weighted_pct(filtered, 'obtuvo_credito_bin')}%",
        "Cuenta de ahorro": f"{weighted_pct(filtered, 'tiene_ahorro_bin')}%",
        "Seguro agropecuario": f"{weighted_pct(filtered, 'tiene_seguro_bin')}%",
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
                "seguro_pct": weighted_pct(group, "tiene_seguro_bin"),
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
                "obtuvo_credito_pct": weighted_pct(group, "obtuvo_credito_bin"),
                "observaciones": len(group),
            }
        )
    map_df = pd.DataFrame(map_rows)
    if not map_df.empty:
        map_df = map_df.sort_values("solicito_credito_pct", ascending=False)

    return kpis, region_df, gap_df, add_gap_columns(map_df), "Streamlit Cloud + Parquet procesado"


def dashboard_from_supabase(db_url: str, filters: dict[str, Any]):
    where_clause = sql_where(filters)
    min_n = int(filters["min_province_n"])

    kpi_sql = f"""
    SELECT
      ROUND(SUM(factor_productor)::numeric, 0) AS productores_representados,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct,
      ROUND((SUM(tiene_ahorro_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS ahorro_pct,
      ROUND((SUM(tiene_seguro_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS seguro_pct,
      ROUND((SUM(recibio_asistencia_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS asistencia_pct
    FROM productores
    WHERE {where_clause};
    """
    region_sql = f"""
    SELECT
      region_txt,
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct,
      ROUND((SUM(tiene_ahorro_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS ahorro_pct,
      ROUND((SUM(tiene_seguro_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS seguro_pct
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
      ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS solicito_credito_pct,
      ROUND((SUM(obtuvo_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS obtuvo_credito_pct,
      COUNT(*) AS observaciones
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

    row = kpi_df.iloc[0].to_dict()
    kpis = {
        "Productores representados": f"{int(row['productores_representados']):,}",
        "Solicito credito": f"{row['solicito_credito_pct']}%",
        "Obtuvo credito": f"{row['obtuvo_credito_pct']}%",
        "Cuenta de ahorro": f"{row['ahorro_pct']}%",
        "Seguro agropecuario": f"{row['seguro_pct']}%",
        "Asistencia tecnica": f"{row['asistencia_pct']}%",
    }
    return (
        kpis,
        run_cached_query(db_url, region_sql),
        run_cached_query(db_url, gap_sql),
        add_gap_columns(run_cached_query(db_url, map_sql)),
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
  ROUND((SUM(solicito_credito_bin * factor_productor) / NULLIF(SUM(factor_productor), 0) * 100)::numeric, 2) AS porcentaje_solicito_credito
FROM productores
WHERE region_txt IS NOT NULL AND factor_productor IS NOT NULL
GROUP BY region_txt
ORDER BY porcentaje_solicito_credito DESC"""

    from groq import Groq

    prompt = f"""
Eres un analista senior de datos agropecuarios y PostgreSQL.
Genera SOLO una consulta SQL SELECT, sin markdown ni explicaciones.
La consulta debe leer exclusivamente la tabla productores.
Usa SIEMPRE factor_productor para porcentajes poblacionales.
Usa alias en espanol legibles para usuario final.
No uses INSERT, UPDATE, DELETE, DROP, ALTER, CREATE ni multiples sentencias.

Contexto del estudio:
{PAPER_TITLE}
Hallazgo central: la exclusion financiera es principalmente territorial y la brecha de genero persiste.

Diccionario:
{DICTIONARY_CONTEXT}

Pregunta: {question}
"""
    client = Groq(api_key=groq_key)
    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    return completion.choices[0].message.content.strip().strip("`")


def summarize_answer(question: str, sql: str, result: pd.DataFrame, groq_key: str | None) -> str:
    if result.empty:
        return "No se encontraron resultados para la pregunta con los filtros actuales."

    preview = result.head(12).to_string(index=False)
    if not groq_key:
        first_row = result.iloc[0].to_dict()
        readable_values = ", ".join(f"{key}: {value}" for key, value in first_row.items())
        return (
            "La consulta se ejecuto correctamente con datos reales. "
            f"El primer resultado reporta {readable_values}. "
            "Los porcentajes mostrados son ponderados con el factor de expansion de la ENA 2025."
        )

    from groq import Groq

    prompt = f"""
Responde en espanol claro para un usuario no tecnico.
No menciones que eres una IA. Explica el resultado en 2 a 4 frases.
Relaciona la respuesta con brechas de genero, etnicidad o territorio si aplica.
No inventes cifras fuera de la tabla.

Pregunta del usuario:
{question}

SQL ejecutado:
{sql}

Resultado:
{preview}
"""
    try:
        client = Groq(api_key=groq_key)
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        return completion.choices[0].message.content.strip()
    except Exception:
        first_row = result.iloc[0].to_dict()
        readable_values = ", ".join(f"{key}: {value}" for key, value in first_row.items())
        return (
            "La consulta se ejecuto correctamente, pero la respuesta conversacional de Groq no estuvo disponible. "
            f"El primer resultado reporta {readable_values}. "
            "Los porcentajes se calcularon con factor de expansion."
        )


def automatic_dashboard_answer(
    question: str,
    kpis: dict[str, str],
    region_df: pd.DataFrame,
    gap_df: pd.DataFrame,
    map_df: pd.DataFrame,
) -> str:
    normalized_question = question.lower()

    if "region" in normalized_question or "territorio" in normalized_question:
        if region_df.empty:
            return "No hay datos regionales disponibles con los filtros actuales."
        ordered = region_df.sort_values("solicito_credito_pct", ascending=True)
        lowest = ordered.iloc[0]
        highest = ordered.iloc[-1]
        return (
            f"La region con menor acceso al credito agropecuario es {lowest['region_txt']}, "
            f"con {lowest['solicito_credito_pct']:.2f}% de solicitud de credito. "
            f"En contraste, {highest['region_txt']} alcanza {highest['solicito_credito_pct']:.2f}%. "
            "Esto refuerza el hallazgo central del proyecto: la brecha financiera tiene un fuerte patron territorial."
        )

    if "mujer" in normalized_question or "hombre" in normalized_question or "genero" in normalized_question:
        sex_df = gap_df[gap_df["grupo"].isin(["Hombre", "Mujer"])]
        if len(sex_df) < 2:
            return "No hay suficientes datos por genero con los filtros actuales."
        man = sex_df[sex_df["grupo"] == "Hombre"].iloc[0]
        woman = sex_df[sex_df["grupo"] == "Mujer"].iloc[0]
        gap = man["solicito_credito_pct"] - woman["solicito_credito_pct"]
        return (
            f"Los hombres registran {man['solicito_credito_pct']:.2f}% de solicitud de credito, "
            f"mientras que las mujeres registran {woman['solicito_credito_pct']:.2f}%. "
            f"La diferencia es de {gap:.2f} puntos porcentuales a favor de los hombres. "
            "Esta brecha es importante porque el modelo del estudio indica que persiste aun controlando por territorio."
        )

    if "indigena" in normalized_question or "indígena" in normalized_question or "etnic" in normalized_question:
        ethnic_df = gap_df[gap_df["grupo"].isin(["Indigena", "No indigena"])]
        if len(ethnic_df) < 2:
            return "No hay suficientes datos por condicion indigena con los filtros actuales."
        indigenous = ethnic_df[ethnic_df["grupo"] == "Indigena"].iloc[0]
        non_indigenous = ethnic_df[ethnic_df["grupo"] == "No indigena"].iloc[0]
        gap = non_indigenous["solicito_credito_pct"] - indigenous["solicito_credito_pct"]
        return (
            f"Los productores indigenas registran {indigenous['solicito_credito_pct']:.2f}% de solicitud de credito, "
            f"frente a {non_indigenous['solicito_credito_pct']:.2f}% en productores no indigenas. "
            f"La brecha descriptiva es de {gap:.2f} puntos porcentuales. "
            "La interpretacion del proyecto es que parte importante de esta diferencia se explica por la concentracion territorial en la Sierra."
        )

    if "provincia" in normalized_question or "mayor brecha" in normalized_question or "menor acceso" in normalized_question:
        if map_df.empty:
            return "No hay datos provinciales disponibles con los filtros actuales."
        lowest = map_df.sort_values("solicito_credito_pct", ascending=True).iloc[0]
        return (
            f"La provincia con menor solicitud de credito en la vista actual es {lowest['departamento']} - {lowest['provincia']}, "
            f"con {lowest['solicito_credito_pct']:.2f}%. "
            f"Su clasificacion es {lowest['nivel_brecha']}. "
            "Este tipo de lectura permite identificar territorios prioritarios para inclusion financiera."
        )

    return (
        f"En la vista actual, {kpis['Solicito credito']} de los productores representados solicito credito "
        f"y {kpis['Obtuvo credito']} lo obtuvo. "
        f"Tambien se observa {kpis['Cuenta de ahorro']} con cuenta de ahorro y solo {kpis['Seguro agropecuario']} con seguro agropecuario. "
        "Estos indicadores muestran una inclusion financiera limitada y justifican analizar brechas por territorio, genero y condicion indigena."
    )


def summarize_from_dashboard_context(
    question: str,
    kpis: dict[str, str],
    region_df: pd.DataFrame,
    gap_df: pd.DataFrame,
    map_df: pd.DataFrame,
    groq_key: str | None,
) -> str:
    region_preview = rename_region_columns(region_df).head(10).to_string(index=False) if not region_df.empty else "Sin datos regionales."
    gap_preview = rename_gap_columns(gap_df).head(10).to_string(index=False) if not gap_df.empty else "Sin datos de grupos."
    province_preview = (
        map_df[["departamento", "provincia", "solicito_credito_pct", "nivel_brecha"]]
        .sort_values("solicito_credito_pct", ascending=True)
        .head(10)
        .to_string(index=False)
        if not map_df.empty
        else "Sin datos provinciales."
    )
    context = f"""
KPIs:
{json.dumps(kpis, ensure_ascii=False)}

Indicadores por region:
{region_preview}

Brechas por grupo:
{gap_preview}

Provincias con menor solicitud de credito:
{province_preview}
"""
    if not groq_key:
        return automatic_dashboard_answer(question, kpis, region_df, gap_df, map_df)

    from groq import Groq

    prompt = f"""
Responde en espanol claro para un usuario no tecnico.
Usa solo los datos del contexto. No inventes cifras.
Explica en 2 a 4 frases y conecta la respuesta con brechas de genero,
etnicidad o territorio cuando corresponda.

Titulo del estudio: {PAPER_TITLE}
Pregunta del usuario: {question}

Contexto disponible en la pagina:
{context}
"""
    try:
        client = Groq(api_key=groq_key)
        completion = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        return completion.choices[0].message.content.strip()
    except Exception:
        return automatic_dashboard_answer(question, kpis, region_df, gap_df, map_df)


def render_speech_button(answer: str) -> None:
    safe_answer = json.dumps(answer)
    components.html(
        f"""
        <div>
          <button
            style="
              background: linear-gradient(135deg, #D6A84F, #A45C40);
              color: #17201B;
              border: none;
              border-radius: 999px;
              padding: .65rem 1rem;
              font-weight: 800;
              cursor: pointer;
              box-shadow: 0 10px 24px rgba(0,0,0,.25);
            "
            onclick='
              const text = {safe_answer};
              window.speechSynthesis.cancel();
              const msg = new SpeechSynthesisUtterance(text);
              msg.lang = "es-PE";
              msg.rate = 0.96;
              window.speechSynthesis.speak(msg);
            '
          >Escuchar respuesta</button>
          <button
            style="
              margin-left: .45rem;
              background: rgba(255,255,255,.12);
              color: #F7F3E8;
              border: 1px solid rgba(247,243,232,.2);
              border-radius: 999px;
              padding: .65rem 1rem;
              font-weight: 700;
              cursor: pointer;
            "
            onclick='window.speechSynthesis.cancel();'
          >Detener lectura</button>
        </div>
        """,
        height=70,
    )


def render_hero(source_label: str) -> None:
    st.markdown(
        f"""
        <div class="hero">
          <h1>{PAPER_TITLE}</h1>
          <div class="badge-row">
            <span class="badge">ENA 2025</span>
            <span class="badge">Big Data cloud</span>
            <span class="badge">Fuente activa: {html.escape(source_label)}</span>
            <span class="badge">IA text-to-SQL</span>
          </div>
          <p>
            Plataforma interactiva para entender como el territorio, el genero y la condicion
            indigena se relacionan con la inclusion financiera agropecuaria en Peru.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpis(kpis: dict[str, str]) -> None:
    items = [
        ("Productores representados", kpis["Productores representados"], "Estimacion poblacional con factor de expansion"),
        ("Solicitaron credito", kpis["Solicito credito"], "Productores que buscaron financiamiento"),
        ("Obtuvieron credito", kpis["Obtuvo credito"], "Acceso efectivo al credito solicitado"),
        ("Cuenta de ahorro", kpis["Cuenta de ahorro"], "Indicador de inclusion financiera"),
        ("Seguro agropecuario", kpis["Seguro agropecuario"], "Cobertura ante riesgo productivo"),
        ("Asistencia tecnica", kpis["Asistencia tecnica"], "Acceso a soporte tecnico productivo"),
    ]
    columns = st.columns(3)
    for index, (label, value, help_text) in enumerate(items):
        with columns[index % 3]:
            st.markdown(
                f"""
                <div class="kpi-card">
                  <div class="kpi-label">{label}</div>
                  <div class="kpi-value">{value}</div>
                  <div class="kpi-help">{help_text}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def rename_region_columns(region_df: pd.DataFrame) -> pd.DataFrame:
    renamed = region_df.rename(
        columns={
            "region_txt": "Region natural",
            "solicito_credito_pct": "Solicito credito",
            "obtuvo_credito_pct": "Obtuvo credito",
            "ahorro_pct": "Cuenta de ahorro",
            "seguro_pct": "Seguro agropecuario",
        }
    )
    return renamed


def rename_gap_columns(gap_df: pd.DataFrame) -> pd.DataFrame:
    return gap_df.rename(
        columns={
            "grupo": "Grupo",
            "solicito_credito_pct": "Solicito credito",
            "obtuvo_credito_pct": "Obtuvo credito",
        }
    )


def render_region_chart(region_df: pd.DataFrame) -> None:
    if region_df.empty:
        st.info("No hay datos regionales con los filtros actuales.")
        return
    display = rename_region_columns(region_df)
    long_df = display.melt(
        id_vars="Region natural",
        value_vars=["Solicito credito", "Obtuvo credito", "Cuenta de ahorro", "Seguro agropecuario"],
        var_name="Indicador",
        value_name="Porcentaje",
    )
    fig = px.bar(
        long_df,
        y="Region natural",
        x="Porcentaje",
        color="Indicador",
        orientation="h",
        barmode="group",
        text="Porcentaje",
        color_discrete_sequence=[PALETTE["gold"], PALETTE["green"], PALETTE["sage"], PALETTE["clay"]],
        labels={"Porcentaje": "Porcentaje ponderado (%)"},
        hover_data={"Porcentaje": ":.2f", "Region natural": True, "Indicador": True},
    )
    fig.update_traces(texttemplate="%{x:.2f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(yaxis_title="", xaxis_title="Porcentaje ponderado (%)")
    st.plotly_chart(plotly_layout(fig, 440), use_container_width=True, config={"displayModeBar": True})
    st.markdown(
        """
        <div class="panel">
        <b>Por que esta grafica importa:</b> compara regiones naturales porque el hallazgo central
        del estudio es territorial. Permite ver si el acceso financiero se concentra en Costa,
        Sierra o Selva y si la brecha se mantiene en varios indicadores, no solo en credito.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_gap_chart(gap_df: pd.DataFrame) -> None:
    if gap_df.empty:
        st.info("No hay datos de brechas con los filtros actuales.")
        return
    display = rename_gap_columns(gap_df)
    long_df = display.melt(
        id_vars="Grupo",
        value_vars=["Solicito credito", "Obtuvo credito"],
        var_name="Indicador",
        value_name="Porcentaje",
    )
    fig = px.bar(
        long_df,
        x="Porcentaje",
        y="Grupo",
        color="Indicador",
        orientation="h",
        barmode="group",
        text="Porcentaje",
        color_discrete_sequence=[PALETTE["gold"], PALETTE["sage"]],
        labels={"Porcentaje": "Porcentaje ponderado (%)"},
        hover_data={"Porcentaje": ":.2f", "Grupo": True, "Indicador": True},
    )
    fig.update_traces(texttemplate="%{x:.2f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(yaxis_title="", xaxis_title="Porcentaje ponderado (%)")
    st.plotly_chart(plotly_layout(fig, 380), use_container_width=True, config={"displayModeBar": True})
    st.markdown(
        """
        <div class="panel">
        <b>Como leer esta comparacion:</b> las barras muestran si la solicitud y obtencion de
        credito cambian entre hombres, mujeres, productores indigenas y no indigenas. Se usa
        para separar brechas sociales visibles de patrones explicados por territorio.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_province_ranking(map_df: pd.DataFrame) -> None:
    if map_df.empty:
        st.info("No hay ranking provincial con los filtros actuales.")
        return

    low = map_df.sort_values("solicito_credito_pct", ascending=True).head(8).copy()
    high = map_df.sort_values("solicito_credito_pct", ascending=False).head(8).copy()
    low["Tipo"] = "Mayor brecha"
    high["Tipo"] = "Mayor inclusion"
    ranking = pd.concat([low, high], ignore_index=True)
    ranking["Provincia"] = ranking["departamento"] + " - " + ranking["provincia"]

    fig = px.bar(
        ranking,
        x="solicito_credito_pct",
        y="Provincia",
        color="Tipo",
        orientation="h",
        text="solicito_credito_pct",
        color_discrete_map={"Mayor brecha": PALETTE["clay"], "Mayor inclusion": PALETTE["green"]},
        labels={"solicito_credito_pct": "Solicito credito (%)"},
        hover_data={
            "solicito_credito_pct": ":.2f",
            "obtuvo_credito_pct": ":.2f",
            "observaciones": True,
            "Tipo": True,
        },
    )
    fig.update_traces(texttemplate="%{x:.2f}%", textposition="outside", cliponaxis=False)
    fig.update_layout(yaxis_title="", xaxis_title="Solicitud de credito ponderada (%)")
    st.plotly_chart(plotly_layout(fig, 520), use_container_width=True, config={"displayModeBar": True})
    st.markdown(
        """
        <div class="panel">
        <b>Por que se muestra un ranking:</b> el promedio nacional oculta extremos locales.
        Este ranking revela provincias con mayor exclusion y provincias con mayor inclusion,
        ayudando a convertir el analisis en una lectura territorial accionable.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_map(map_df: pd.DataFrame, map_theme: str) -> None:
    if map_df.empty:
        st.info("No hay provincias disponibles con los filtros actuales.")
        return

    boundaries = load_department_boundaries()
    layers: list[pdk.Layer] = []
    if boundaries:
        layers.append(
            pdk.Layer(
                "GeoJsonLayer",
                data=boundaries,
                stroked=True,
                filled=True,
                get_fill_color=[20, 44, 35, 28] if map_theme == "Oscuro" else [46, 111, 64, 24],
                get_line_color=[247, 243, 232, 145] if map_theme == "Oscuro" else [24, 58, 46, 150],
                line_width_min_pixels=1,
                pickable=False,
            )
        )

    layers.append(
        pdk.Layer(
            "ScatterplotLayer",
            data=map_df,
            get_position="[longitud, latitud]",
            get_radius=10500,
            get_fill_color="color",
            get_line_color=[255, 255, 255, 210],
            line_width_min_pixels=1,
            pickable=True,
            auto_highlight=True,
        )
    )

    tooltip = {
        "html": """
        <div style="font-family:Inter,Segoe UI,sans-serif;">
          <b>{departamento} - {provincia}</b><br/>
          Solicito credito: <b>{solicitud_credito}</b><br/>
          Nivel: <b>{nivel_brecha}</b><br/>
          Observaciones: {observaciones}
        </div>
        """,
        "style": {"backgroundColor": "#F7F3E8", "color": "#17201B"},
    }
    style = (
        "https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json"
        if map_theme == "Oscuro"
        else "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json"
    )
    st.pydeck_chart(
        pdk.Deck(
            layers=layers,
            initial_view_state=pdk.ViewState(latitude=-9.19, longitude=-75.02, zoom=4.4),
            tooltip=tooltip,
            map_style=style,
        ),
        use_container_width=True,
    )


def render_ai_panel(
    db_url: str | None,
    groq_key: str | None,
    source_label: str,
    kpis: dict[str, str],
    region_df: pd.DataFrame,
    gap_df: pd.DataFrame,
    map_df: pd.DataFrame,
) -> None:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.subheader("Consulta a la IA sobre las brechas")
    st.markdown(
        """
        <div class="section-note">
        Haz una pregunta en lenguaje natural. Si Supabase esta conectado, el sistema genera SQL,
        lo valida y consulta la base cloud. Si la fuente activa es el Parquet procesado, responde
        con los indicadores ya cargados en esta pagina.
        </div>
        """,
        unsafe_allow_html=True,
    )

    examples = [
        "Que regiones tienen menor acceso al credito agropecuario?",
        "Cual es la brecha entre hombres y mujeres en solicitud de credito?",
        "Los productores indigenas tienen menor acceso al credito?",
        "Cuales son las provincias con mayor brecha financiera?",
        "Que indicador muestra mayor exclusion financiera?",
    ]
    selected = st.selectbox("Preguntas sugeridas", examples)
    question = st.text_area(
        "Escribe tu pregunta",
        value=selected,
        height=95,
        placeholder="Ejemplo: Cual es la diferencia entre Costa y Sierra en acceso al credito?",
    )

    col_ask, col_status = st.columns([0.28, 0.72])
    with col_ask:
        ask = st.button("Consultar IA", type="primary", use_container_width=True)
    with col_status:
        if source_label == "Supabase Cloud + PostGIS":
            st.success("Conectado a Supabase para responder con datos reales.")
        elif "Parquet" in source_label:
            st.success("Respuestas habilitadas con los datos procesados cargados en la pagina.")
        else:
            st.warning("Para consultas SQL en vivo, configura Supabase en Streamlit Secrets.")

    if ask:
        if db_url:
            with st.spinner("Generando SQL, validando seguridad y consultando Supabase..."):
                try:
                    sql = generate_sql(question, groq_key)
                    valid, error = is_safe_select(sql)
                    if not valid:
                        st.error(error)
                        st.session_state["ai_sql"] = sql
                    else:
                        result = run_query(db_url, with_limit(sql, 200))
                        answer = summarize_answer(question, sql, result, groq_key)
                        st.session_state["ai_sql"] = sql
                        st.session_state["ai_result"] = result
                        st.session_state["ai_answer"] = answer
                except Exception:
                    answer = summarize_from_dashboard_context(question, kpis, region_df, gap_df, map_df, None)
                    st.session_state["ai_sql"] = ""
                    st.session_state["ai_result"] = None
                    st.session_state["ai_answer"] = answer
        elif "Parquet" in source_label:
            with st.spinner("Interpretando los datos cargados en la pagina..."):
                answer = summarize_from_dashboard_context(question, kpis, region_df, gap_df, map_df, groq_key)
                st.session_state["ai_sql"] = ""
                st.session_state["ai_result"] = None
                st.session_state["ai_answer"] = answer
        else:
            st.error("Falta configurar Supabase o incluir una fuente de datos procesada.")

    if st.session_state.get("ai_answer"):
        answer = st.session_state["ai_answer"]
        st.markdown(
            f"""
            <div class="answer-card">
              <b>Respuesta interpretada</b><br/><br/>
              {html.escape(answer)}
            </div>
            """,
            unsafe_allow_html=True,
        )
        render_speech_button(answer)

    if st.session_state.get("ai_sql"):
        with st.expander("Ver SQL generado y resultado"):
            st.code(st.session_state["ai_sql"], language="sql")
            if st.session_state.get("ai_result") is not None:
                st.dataframe(st.session_state["ai_result"], use_container_width=True)

    st.markdown("</div>", unsafe_allow_html=True)


def render_insight() -> None:
    st.markdown(
        """
        <div class="insight-card">
          <h3 style="margin-top:0;">Lectura central del estudio</h3>
          <p>
            El acceso al credito agropecuario no se distribuye de forma homogenea.
            La evidencia muestra un patron territorial fuerte: la Sierra concentra
            menores niveles de solicitud y obtencion de credito frente a la Costa.
            La brecha indigena descriptiva se entiende mejor al considerar ese
            componente territorial, mientras que la brecha de genero se mantiene
            incluso despues de controlar por region, educacion y edad.
          </p>
          <p style="margin-bottom:0;color:rgba(247,243,232,.72);">
            En terminos de politica publica, el resultado apunta a inclusion financiera
            territorial, asistencia tecnica y servicios adaptados a productores familiares.
          </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_usage_guide() -> None:
    st.subheader("De que trata esta pagina y como usarla")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
            <div class="panel">
            <b>Proposito</b><br/>
            Esta pagina convierte microdatos de la ENA 2025 en una lectura accesible sobre
            brechas de acceso a credito agropecuario. No solo muestra porcentajes: ayuda a
            interpretar patrones por territorio, genero y condicion indigena.
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """
            <div class="panel">
            <b>Como navegar</b><br/>
            Usa los filtros laterales para explorar grupos. Revisa primero los KPIs, luego
            las regiones, despues el mapa provincial y finalmente consulta a la IA para
            transformar los resultados en explicaciones claras.
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_data_origin() -> None:
    st.subheader("Origen y preparacion de los datos")
    st.markdown(
        f"""
        <div class="panel">
        <b>Fuente oficial:</b> los datos provienen de la ENA 2025 (Encuesta Nacional
        Agropecuaria) publicada por el INEI en su
        <a href="{INEI_CATALOG_URL}" target="_blank" style="color:#D6A84F;font-weight:800;">
        catalogo de bases de datos</a>.<br/><br/>

        La ENA no entrega una sola tabla lista para analizar. La fuente original esta organizada
        en 21 modulos tematicos. Dentro de esos modulos existen CSV, diccionarios de datos y
        documentacion tecnica. En total se revisaron aproximadamente 30 CSV originales.
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="panel">
        <b>Proceso ETL aplicado:</b><br/>
        1. Lectura de archivos originales con formato de ENA.<br/>
        2. Normalizacion de nombres, tipos y codigos.<br/>
        3. Limpieza de nulos y valores inconsistentes.<br/>
        4. Union por llave del productor: anio, segmento, productor y unidad agropecuaria.<br/>
        5. Seleccion de modulos relevantes: caratula geografica, productor/familia,
        credito, extension agraria y produccion agricola.<br/>
        6. Construccion de una tabla analitica final de 41,164 productores y 45 variables.<br/><br/>
        El archivo Parquet utilizado por la aplicacion no es la fuente original: es el resultado
        procesado del ETL. La fuente primaria sigue siendo ENA 2025 del INEI.
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_methodology(source_label: str) -> None:
    render_usage_guide()
    st.markdown("<br/>", unsafe_allow_html=True)
    render_data_origin()
    st.markdown("<br/>", unsafe_allow_html=True)
    st.subheader("Como interpretar este sistema")
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(
            """
            <div class="panel">
            <b>Datos</b><br/>
            Microdatos ENA 2025 integrados en una tabla analitica de productores.
            Los porcentajes usan factor de expansion, no conteos simples.
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """
            <div class="panel">
            <b>Escalabilidad</b><br/>
            Colab procesa, Supabase almacena, Streamlit Cloud publica y el usuario
            consulta desde navegador sin depender de hardware local.
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            f"""
            <div class="panel">
            <b>Fuente activa</b><br/>
            {html.escape(source_label)}<br/>
            El chat ejecuta consultas reales cuando Supabase esta conectado.
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_sidebar_status(source_label: str, db_url: str | None, groq_key: str | None) -> None:
    _ = source_label, db_url, groq_key
    with st.sidebar:
        st.markdown("---")
        st.markdown(
            """
            **Nota:** los porcentajes representan poblacion expandida.
            No son porcentajes simples de la muestra.
            """
        )


def main() -> None:
    st.set_page_config(page_title=PAPER_TITLE, page_icon="ENA", layout="wide")
    with st.sidebar:
        theme_mode = st.radio("Tema visual", ["Oscuro", "Claro"], horizontal=True, key="theme_mode")
    inject_theme(theme_mode)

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

    render_sidebar_status(source_label, db_url, groq_key)
    render_hero(source_label)
    render_kpis(kpis)

    st.markdown("<br/>", unsafe_allow_html=True)
    render_ai_panel(db_url, groq_key, source_label, kpis, region_df, gap_df, map_df)

    st.markdown("<br/>", unsafe_allow_html=True)
    section = st.radio(
        "Secciones del analisis",
        ["Panorama territorial", "Brechas por grupo", "Mapa interactivo", "Escalabilidad y metodo"],
        horizontal=True,
        key="active_section",
    )

    if section == "Panorama territorial":
        st.subheader("Acceso financiero por region natural")
        st.markdown(
            '<div class="section-note">Pasa el cursor sobre cada barra para ver el indicador y el porcentaje ponderado.</div>',
            unsafe_allow_html=True,
        )
        render_region_chart(region_df)
        render_insight()

    if section == "Brechas por grupo":
        st.subheader("Comparacion por genero y condicion indigena")
        st.markdown(
            '<div class="section-note">Las etiquetas estan expresadas en lenguaje de usuario, no como nombres tecnicos de columnas.</div>',
            unsafe_allow_html=True,
        )
        render_gap_chart(gap_df)

    if section == "Mapa interactivo":
        col_map, col_rank = st.columns([1.12, 0.88])
        with col_map:
            st.subheader("Mapa provincial de brechas")
            st.markdown(
                '<div class="section-note">Los limites departamentales se muestran como referencia; los puntos resumen provincias con datos suficientes.</div>',
                unsafe_allow_html=True,
            )
            render_map(map_df, filters["map_theme"])
            st.markdown(
                """
                <div class="panel">
                <b>Como leer el mapa:</b> cada punto resume una provincia y su color indica
                el nivel de brecha en solicitud de credito. Al pasar el cursor puedes ver
                provincia, porcentaje, nivel de brecha y observaciones usadas.
                </div>
                """,
                unsafe_allow_html=True,
            )
        with col_rank:
            st.subheader("Provincias extremas")
            st.markdown(
                '<div class="section-note">Comparacion entre provincias con menor y mayor acceso a credito.</div>',
                unsafe_allow_html=True,
            )
            render_province_ranking(map_df)

    if section == "Escalabilidad y metodo":
        render_methodology(source_label)


if __name__ == "__main__":
    main()
