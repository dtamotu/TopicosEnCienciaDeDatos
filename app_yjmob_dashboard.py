import os
import json
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, dcc, html, dash_table, Input, Output

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, "cache_yjmob")
os.makedirs(CACHE_DIR, exist_ok=True)

DATASETS = {
    "Dataset 1 - BAU": "yjmob100k-dataset1.csv",
    "Dataset 2 - BAU + emergencia": "yjmob100k-dataset2.csv"
}

CHUNKSIZE = 1_000_000
MAX_ROWS = None
EXCLUDE_DAY_27_DEFAULT = False
CELL_SIZE_KM = 0.5

ALIASES = {
    "user_id": ["user_id", "userid", "user", "uid", "id", "user id"],
    "day": ["day", "d"],
    "timeslot": ["timeslot", "time_slot", "time slot", "slot", "t"],
    "x": ["x", "cell_x", "grid_x", "lon", "longitude"],
    "y": ["y", "cell_y", "grid_y", "lat", "latitude"]
}


def norm_col(name):
    return str(name).strip().lower().replace("-", "_")


def infer_columns(path):
    sample = pd.read_csv(path, nrows=5)
    normalized = {norm_col(c): c for c in sample.columns}
    found = {}
    for target, names in ALIASES.items():
        for n in names:
            key = norm_col(n)
            if key in normalized:
                found[target] = normalized[key]
                break
    if len(found) == 5:
        return True, found
    sample2 = pd.read_csv(path, nrows=5, header=None)
    if sample2.shape[1] < 5:
        raise ValueError("El archivo no tiene al menos 5 columnas: user_id, day, timeslot, x, y")
    return False, {"user_id": 0, "day": 1, "timeslot": 2, "x": 3, "y": 4}


def chunks(path):
    has_header, colmap = infer_columns(path)
    read_rows = 0
    if has_header:
        reader = pd.read_csv(path, usecols=list(colmap.values()), chunksize=CHUNKSIZE)
        for part in reader:
            part = part.rename(columns={v: k for k, v in colmap.items()})
            part = clean_chunk(part)
            if MAX_ROWS is not None:
                remaining = MAX_ROWS - read_rows
                if remaining <= 0:
                    break
                part = part.head(remaining)
            read_rows += len(part)
            if len(part) > 0:
                yield part
    else:
        reader = pd.read_csv(
            path,
            header=None,
            usecols=[0, 1, 2, 3, 4],
            names=["user_id", "day", "timeslot", "x", "y"],
            chunksize=CHUNKSIZE
        )
        for part in reader:
            part = clean_chunk(part)
            if MAX_ROWS is not None:
                remaining = MAX_ROWS - read_rows
                if remaining <= 0:
                    break
                part = part.head(remaining)
            read_rows += len(part)
            if len(part) > 0:
                yield part


def clean_chunk(df):
    df = df[["user_id", "day", "timeslot", "x", "y"]].copy()
    for col in ["user_id", "day", "timeslot", "x", "y"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def counter_to_df(counter, columns):
    if len(counter) == 0:
        return pd.DataFrame(columns=columns)
    rows = []
    for key, value in counter.items():
        if isinstance(key, tuple):
            rows.append(list(key) + [value])
        else:
            rows.append([key, value])
    return pd.DataFrame(rows, columns=columns)


def prepare_dataset(label, path):
    tag = label.replace(" ", "_").replace("-", "_").replace("+", "_")
    summary_path = os.path.join(CACHE_DIR, f"{tag}_summary.json")
    required = [
        summary_path,
        os.path.join(CACHE_DIR, f"{tag}_daily.csv"),
        os.path.join(CACHE_DIR, f"{tag}_timeslot.csv"),
        os.path.join(CACHE_DIR, f"{tag}_day_timeslot.csv"),
        os.path.join(CACHE_DIR, f"{tag}_cell_counts.csv"),
        os.path.join(CACHE_DIR, f"{tag}_user_counts.csv"),
        os.path.join(CACHE_DIR, f"{tag}_user_cells.csv"),
        os.path.join(CACHE_DIR, f"{tag}_home_ratio.csv"),
        os.path.join(CACHE_DIR, f"{tag}_rg.csv"),
    ]
    if all(os.path.exists(p) for p in required):
        return

    total_rows = 0
    unique_users = set()
    null_counts = Counter()
    range_errors = Counter()
    daily = Counter()
    timeslot = Counter()
    day_timeslot = Counter()
    cell_counts = Counter()
    user_counts = Counter()
    user_cell_counts = Counter()
    period_stats = defaultdict(lambda: [0, 0.0, 0.0, 0.0])
    active_user_day = defaultdict(set)

    for df in chunks(path):
        total_rows += len(df)
        for col in ["user_id", "day", "timeslot", "x", "y"]:
            null_counts[col] += int(df[col].isna().sum())

        valid = df.dropna(subset=["user_id", "day", "timeslot", "x", "y"]).copy()
        valid["user_id"] = valid["user_id"].astype("int64")
        valid["day"] = valid["day"].astype("int16")
        valid["timeslot"] = valid["timeslot"].astype("int16")
        valid["x"] = valid["x"].astype("int16")
        valid["y"] = valid["y"].astype("int16")

        range_errors["day_fuera_0_74"] += int(((valid["day"] < 0) | (valid["day"] > 74)).sum())
        range_errors["timeslot_fuera_0_47"] += int(((valid["timeslot"] < 0) | (valid["timeslot"] > 47)).sum())
        range_errors["x_fuera_1_200"] += int(((valid["x"] < 1) | (valid["x"] > 200)).sum())
        range_errors["y_fuera_1_200"] += int(((valid["y"] < 1) | (valid["y"] > 200)).sum())

        valid = valid[(valid["day"].between(0, 74)) & (valid["timeslot"].between(0, 47)) & (valid["x"].between(1, 200)) & (valid["y"].between(1, 200))]
        if len(valid) == 0:
            continue

        valid["cell"] = valid["x"].astype("int32") * 1000 + valid["y"].astype("int32")
        valid["period"] = np.where(valid["day"] <= 59, "BAU días 0-59", "Emergencia días 60-74")

        unique_users.update(valid["user_id"].unique().tolist())

        for k, v in valid.groupby("day").size().items():
            daily[int(k)] += int(v)
        for k, v in valid.groupby("timeslot").size().items():
            timeslot[int(k)] += int(v)
        for k, v in valid.groupby(["day", "timeslot"]).size().items():
            day_timeslot[(int(k[0]), int(k[1]))] += int(v)
        for k, v in valid.groupby("cell").size().items():
            cell_counts[int(k)] += int(v)
        for k, v in valid.groupby("user_id").size().items():
            user_counts[int(k)] += int(v)
        for k, v in valid.groupby(["user_id", "cell"]).size().items():
            user_cell_counts[(int(k[0]), int(k[1]))] += int(v)
        for k, g in valid[["day", "user_id"]].drop_duplicates().groupby("day"):
            active_user_day[int(k)].update(g["user_id"].astype("int64").tolist())

        grouped = valid.groupby(["period", "user_id"]).agg(
            n=("x", "size"),
            sum_x=("x", "sum"),
            sum_y=("y", "sum"),
            sum_r2=("x", lambda s: float((s.astype("float64") ** 2).sum()))
        ).reset_index()
        y2 = valid.groupby(["period", "user_id"])["y"].apply(lambda s: float((s.astype("float64") ** 2).sum())).reset_index(name="sum_y2")
        grouped = grouped.merge(y2, on=["period", "user_id"], how="left")
        grouped["sum_r2"] = grouped["sum_r2"] + grouped["sum_y2"]
        for row in grouped.itertuples(index=False):
            key = (str(row.period), int(row.user_id))
            period_stats[key][0] += int(row.n)
            period_stats[key][1] += float(row.sum_x)
            period_stats[key][2] += float(row.sum_y)
            period_stats[key][3] += float(row.sum_r2)

    daily_df = counter_to_df(daily, ["day", "pings"])
    daily_df["active_users"] = daily_df["day"].map(lambda d: len(active_user_day.get(int(d), set()))) if len(daily_df) else []
    daily_df = daily_df.sort_values("day")
    daily_df.to_csv(os.path.join(CACHE_DIR, f"{tag}_daily.csv"), index=False)

    timeslot_df = counter_to_df(timeslot, ["timeslot", "pings"]).sort_values("timeslot")
    timeslot_df["hora"] = timeslot_df["timeslot"].apply(lambda t: f"{int(t)//2:02d}:{'30' if int(t)%2 else '00'}") if len(timeslot_df) else []
    timeslot_df.to_csv(os.path.join(CACHE_DIR, f"{tag}_timeslot.csv"), index=False)

    counter_to_df(day_timeslot, ["day", "timeslot", "pings"]).sort_values(["day", "timeslot"]).to_csv(os.path.join(CACHE_DIR, f"{tag}_day_timeslot.csv"), index=False)

    cell_df = counter_to_df(cell_counts, ["cell", "pings"])
    if len(cell_df):
        cell_df["x"] = cell_df["cell"] // 1000
        cell_df["y"] = cell_df["cell"] % 1000
        cell_df = cell_df[["x", "y", "pings"]].sort_values("pings", ascending=False)
    cell_df.to_csv(os.path.join(CACHE_DIR, f"{tag}_cell_counts.csv"), index=False)

    user_df = counter_to_df(user_counts, ["user_id", "pings"]).sort_values("pings", ascending=False)
    user_df.to_csv(os.path.join(CACHE_DIR, f"{tag}_user_counts.csv"), index=False)

    user_cells = defaultdict(int)
    home_max = defaultdict(int)
    for (u, c), n in user_cell_counts.items():
        user_cells[u] += 1
        if n > home_max[u]:
            home_max[u] = n
    user_cells_df = pd.DataFrame({"user_id": list(user_cells.keys()), "unique_cells": list(user_cells.values())})
    user_cells_df.to_csv(os.path.join(CACHE_DIR, f"{tag}_user_cells.csv"), index=False)

    home_rows = []
    for u, n in user_counts.items():
        home_rows.append({"user_id": u, "home_ratio": home_max.get(u, 0) / n if n else np.nan})
    pd.DataFrame(home_rows).to_csv(os.path.join(CACHE_DIR, f"{tag}_home_ratio.csv"), index=False)

    rg_rows = []
    for (period, u), values in period_stats.items():
        n, sx, sy, sr2 = values
        if n > 0:
            mx = sx / n
            my = sy / n
            rg = np.sqrt(max((sr2 / n) - (mx * mx + my * my), 0.0)) * CELL_SIZE_KM
            rg_rows.append({"period": period, "user_id": u, "rg_km": rg, "pings": n})
    pd.DataFrame(rg_rows).to_csv(os.path.join(CACHE_DIR, f"{tag}_rg.csv"), index=False)

    summary = {
        "dataset": label,
        "file": os.path.basename(path),
        "rows_read": int(total_rows),
        "unique_users": int(len(unique_users)),
        "nulls": dict(null_counts),
        "range_errors": dict(range_errors),
        "max_rows_mode": MAX_ROWS,
        "chunksize": CHUNKSIZE
    }
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)


def load_poi_categories_map():
    path = os.path.join(BASE_DIR, "POI_datacategories.csv")
    if not os.path.exists(path):
        return {}
    try:
        df = pd.read_csv(path)
        if df.shape[1] < 2:
            return {}
        key_col = df.columns[0]
        val_col = df.columns[1]
        out = {}
        for _, row in df.iterrows():
            out[str(row[key_col])] = str(row[val_col])
            try:
                out[str(int(row[key_col]))] = str(row[val_col])
            except Exception:
                pass
        return out
    except Exception:
        return {}


def prepare_poi_cache():
    poi_path = os.path.join(BASE_DIR, "cell_POIcat.csv")
    out_cells = os.path.join(CACHE_DIR, "poi_cells.csv")
    out_cats = os.path.join(CACHE_DIR, "poi_categories.csv")
    if not os.path.exists(poi_path) or (os.path.exists(out_cells) and os.path.exists(out_cats)):
        return
    df = pd.read_csv(poi_path)
    cols_norm = {norm_col(c): c for c in df.columns}
    x_col = None
    y_col = None
    for cand in ["x", "cell_x", "grid_x"]:
        if cand in cols_norm:
            x_col = cols_norm[cand]
            break
    for cand in ["y", "cell_y", "grid_y"]:
        if cand in cols_norm:
            y_col = cols_norm[cand]
            break
    if x_col is None or y_col is None:
        x_col = df.columns[0]
        y_col = df.columns[1]
    df = df.rename(columns={x_col: "x", y_col: "y"})
    cat_cols = [c for c in df.columns if c not in ["x", "y"]]
    for c in cat_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    df["x"] = pd.to_numeric(df["x"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df = df.dropna(subset=["x", "y"])
    df["x"] = df["x"].astype(int)
    df["y"] = df["y"].astype(int)
    df["total_poi"] = df[cat_cols].sum(axis=1) if cat_cols else 0
    df[["x", "y", "total_poi"]].to_csv(out_cells, index=False)
    cat_map = load_poi_categories_map()
    cat_rows = []
    for c in cat_cols:
        total = float(df[c].sum())
        label = cat_map.get(str(c), c)
        raw = str(c)
        digits = "".join([ch for ch in raw if ch.isdigit()])
        if digits:
            label = cat_map.get(digits, label)
        cat_rows.append({"category": label, "raw_category": c, "total_poi": total})
    pd.DataFrame(cat_rows).sort_values("total_poi", ascending=False).to_csv(out_cats, index=False)


def load_poi_cells():
    path = os.path.join(CACHE_DIR, "poi_cells.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path)


def load_poi_categories():
    path = os.path.join(CACHE_DIR, "poi_categories.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path)


def prepare_all():
    prepare_poi_cache()
    for label, filename in DATASETS.items():
        path = os.path.join(BASE_DIR, filename)
        if os.path.exists(path):
            prepare_dataset(label, path)


def tag(label):
    return label.replace(" ", "_").replace("-", "_").replace("+", "_")


def load_csv(label, suffix):
    path = os.path.join(CACHE_DIR, f"{tag(label)}_{suffix}.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path)


def load_summary(label):
    path = os.path.join(CACHE_DIR, f"{tag(label)}_summary.json")
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def available_labels():
    labels = []
    for label, filename in DATASETS.items():
        if os.path.exists(os.path.join(BASE_DIR, filename)) and os.path.exists(os.path.join(CACHE_DIR, f"{tag(label)}_summary.json")):
            labels.append(label)
    return labels


def apply_day_filter(df, exclude_day_27):
    if exclude_day_27 and "day" in df.columns:
        return df[df["day"] != 27].copy()
    return df.copy()


def make_summary_table(label):
    s = load_summary(label)
    rows = []
    rows.append({"métrica": "archivo", "valor": s.get("file", "")})
    rows.append({"métrica": "registros leídos", "valor": f"{s.get('rows_read', 0):,}"})
    rows.append({"métrica": "usuarios únicos", "valor": f"{s.get('unique_users', 0):,}"})
    for k, v in s.get("nulls", {}).items():
        rows.append({"métrica": f"nulos en {k}", "valor": f"{v:,}"})
    for k, v in s.get("range_errors", {}).items():
        rows.append({"métrica": k, "valor": f"{v:,}"})
    if s.get("max_rows_mode") is not None:
        rows.append({"métrica": "modo", "valor": f"muestra de {s.get('max_rows_mode'):,} filas"})
    else:
        rows.append({"métrica": "modo", "valor": "dataset completo"})
    return pd.DataFrame(rows)


def day27_diagnosis(label):
    daily = load_csv(label, "daily")
    if daily.empty or 27 not in set(daily["day"]):
        return "No hay día 27 disponible en este dataset."
    base = daily[daily["day"] != 27]["pings"]
    if len(base) < 2:
        return "No hay suficientes días para calcular anomalía."
    mu = base.mean()
    sd = base.std(ddof=1)
    d27 = float(daily.loc[daily["day"] == 27, "pings"].iloc[0])
    z = (d27 - mu) / sd if sd > 0 else np.nan
    pct = 100 * (d27 - mu) / mu if mu > 0 else np.nan
    return f"Día 27: {d27:,.0f} pings. Promedio sin día 27: {mu:,.0f}. Diferencia: {pct:.1f}%. z-score: {z:.2f}."


def hypothesis_table(label):
    rows = [
        {
            "hipótesis": "H1: El día 27 es una anomalía negativa visible en el conteo de pings.",
            "cómo verla": "Temporal → línea de pings por día; activar/desactivar excluir día 27.",
            "criterio simple": "Si el z-score del día 27 es menor que -2, hay evidencia descriptiva fuerte."
        },
        {
            "hipótesis": "H2: La actividad no es uniforme durante el día; hay picos por timeslot.",
            "cómo verla": "Temporal → barras por timeslot y heatmap día-timeslot.",
            "criterio simple": "Si algunos timeslots superan claramente la mediana diaria, hay patrón horario."
        },
        {
            "hipótesis": "H3: La movilidad espacial está sesgada: pocas celdas concentran muchos pings.",
            "cómo verla": "Espacial → mapa de calor y ranking de celdas.",
            "criterio simple": "Si las primeras celdas acumulan una fracción alta del total, hay concentración tipo cola larga."
        },
        {
            "hipótesis": "H4: Los usuarios no tienen la misma cantidad de registros; la distribución de pings por usuario es sesgada.",
            "cómo verla": "Usuario → histograma logarítmico de pings por usuario.",
            "criterio simple": "Si media > mediana y hay cola derecha larga, no es uniforme."
        },
        {
            "hipótesis": "H5: En Dataset 2 la emergencia reduce el radio de giro individual.",
            "cómo verla": "Emergencia → boxplot de radio de giro BAU vs emergencia.",
            "criterio simple": "Si la mediana de emergencia baja respecto a BAU, hay contracción espacial descriptiva."
        },
        {
            "hipótesis": "H6: Muchos usuarios pasan una gran proporción de pings en su celda dominante o 'hogar'.",
            "cómo verla": "Usuario → histograma de proporción en celda dominante.",
            "criterio simple": "Si gran masa está cerca de 0.5 o más, hay fuerte fijeza espacial."
        }
    ]
    return pd.DataFrame(rows)


prepare_all()
labels = available_labels()
if not labels:
    raise FileNotFoundError(
        "No encontré los CSV. Coloca este archivo .py en la misma carpeta que yjmob100k-dataset1.csv, yjmob100k-dataset2.csv, cell_POIcat.csv y POI_datacategories.csv."
    )

app = Dash(__name__)
app.title = "YJMob100K EDA Dashboard"

app.layout = html.Div(
    style={"fontFamily": "Arial", "padding": "18px"},
    children=[
        html.H1("Dashboard exploratorio YJMob100K"),
        html.Div([
            html.Label("Dataset"),
            dcc.Dropdown(labels, labels[0], id="dataset", clearable=False, style={"width": "420px"}),
            dcc.Checklist(
                options=[{"label": "Excluir día 27 en gráficos temporales", "value": "exclude27"}],
                value=["exclude27"] if EXCLUDE_DAY_27_DEFAULT else [],
                id="exclude27",
                style={"marginTop": "10px"}
            )
        ]),
        html.Hr(),
        dcc.Tabs([
            dcc.Tab(label="1. Resumen y calidad", children=[
                html.Br(),
                html.Div(id="day27_text", style={"fontWeight": "bold", "marginBottom": "10px"}),
                dash_table.DataTable(
                    id="summary_table",
                    page_size=20,
                    style_cell={"textAlign": "left", "padding": "6px"},
                    style_header={"fontWeight": "bold"}
                )
            ]),
            dcc.Tab(label="2. Temporal", children=[
                html.Br(),
                dcc.Graph(id="daily_line"),
                dcc.Graph(id="timeslot_bar"),
                dcc.Graph(id="day_timeslot_heatmap")
            ]),
            dcc.Tab(label="3. Espacial", children=[
                html.Br(),
                dcc.Slider(10, 200, 10, value=50, id="top_cells", tooltip={"placement": "bottom", "always_visible": True}),
                dcc.Graph(id="spatial_heatmap"),
                dcc.Graph(id="top_cells_bar")
            ]),
            dcc.Tab(label="4. POI", children=[
                html.Br(),
                html.Div("Esta pestaña aparece si cell_POIcat.csv está en la misma carpeta.", style={"marginBottom": "8px"}),
                dcc.Graph(id="poi_scatter"),
                dcc.Graph(id="poi_categories_bar")
            ]),
            dcc.Tab(label="5. Usuario", children=[
                html.Br(),
                dcc.Graph(id="user_pings_hist"),
                dcc.Graph(id="user_cells_hist"),
                dcc.Graph(id="home_ratio_hist")
            ]),
            dcc.Tab(label="6. Emergencia Dataset 2", children=[
                html.Br(),
                dcc.Graph(id="rg_box"),
                dcc.Graph(id="rg_violin")
            ]),
            dcc.Tab(label="7. Preguntas e hipótesis", children=[
                html.Br(),
                dash_table.DataTable(
                    id="hypothesis_table",
                    page_size=10,
                    style_cell={"textAlign": "left", "whiteSpace": "normal", "height": "auto", "padding": "7px"},
                    style_header={"fontWeight": "bold"}
                )
            ])
        ])
    ]
)


@app.callback(
    Output("summary_table", "data"),
    Output("summary_table", "columns"),
    Output("day27_text", "children"),
    Input("dataset", "value")
)
def update_summary(label):
    df = make_summary_table(label)
    return df.to_dict("records"), [{"name": c, "id": c} for c in df.columns], day27_diagnosis(label)


@app.callback(
    Output("daily_line", "figure"),
    Output("timeslot_bar", "figure"),
    Output("day_timeslot_heatmap", "figure"),
    Input("dataset", "value"),
    Input("exclude27", "value")
)
def update_temporal(label, exclude_values):
    exclude = "exclude27" in exclude_values
    daily = apply_day_filter(load_csv(label, "daily"), exclude)
    timeslot = load_csv(label, "timeslot")
    dt = apply_day_filter(load_csv(label, "day_timeslot"), exclude)

    fig_daily = go.Figure()
    if not daily.empty:
        fig_daily.add_trace(go.Scatter(x=daily["day"], y=daily["pings"], mode="lines+markers", name="pings"))
        fig_daily.add_trace(go.Scatter(x=daily["day"], y=daily["active_users"], mode="lines+markers", name="usuarios activos", yaxis="y2"))
        if 27 in set(daily["day"]):
            y27 = daily.loc[daily["day"] == 27, "pings"].iloc[0]
            fig_daily.add_trace(go.Scatter(x=[27], y=[y27], mode="markers", marker={"size": 14, "symbol": "x"}, name="día 27"))
    fig_daily.update_layout(
        title="Pings y usuarios activos por día",
        xaxis_title="día",
        yaxis_title="pings",
        yaxis2={"title": "usuarios activos", "overlaying": "y", "side": "right"},
        hovermode="x unified"
    )

    fig_timeslot = px.bar(timeslot, x="hora", y="pings", title="Pings por timeslot de 30 minutos") if not timeslot.empty else go.Figure()
    fig_timeslot.update_layout(xaxis_title="hora", yaxis_title="pings")

    if not dt.empty:
        pivot = dt.pivot_table(index="day", columns="timeslot", values="pings", aggfunc="sum", fill_value=0)
        fig_heat = px.imshow(np.log1p(pivot), aspect="auto", title="Heatmap log(1+pings): día vs timeslot")
        fig_heat.update_layout(xaxis_title="timeslot", yaxis_title="día")
    else:
        fig_heat = go.Figure()
    return fig_daily, fig_timeslot, fig_heat


@app.callback(
    Output("spatial_heatmap", "figure"),
    Output("top_cells_bar", "figure"),
    Input("dataset", "value"),
    Input("top_cells", "value")
)
def update_spatial(label, top_n):
    cells = load_csv(label, "cell_counts")
    if cells.empty:
        return go.Figure(), go.Figure()
    grid = cells.pivot_table(index="y", columns="x", values="pings", aggfunc="sum", fill_value=0)
    fig_map = px.imshow(np.log1p(grid), origin="lower", aspect="equal", title="Mapa de calor espacial log(1+pings)")
    fig_map.update_layout(xaxis_title="x", yaxis_title="y")

    top = cells.head(int(top_n)).copy()
    top["celda"] = "(" + top["x"].astype(str) + "," + top["y"].astype(str) + ")"
    fig_top = px.bar(top.sort_values("pings"), x="pings", y="celda", orientation="h", title=f"Top {int(top_n)} celdas más visitadas")
    fig_top.update_layout(xaxis_title="pings", yaxis_title="celda")
    return fig_map, fig_top


@app.callback(
    Output("poi_scatter", "figure"),
    Output("poi_categories_bar", "figure"),
    Input("dataset", "value"),
    Input("top_cells", "value")
)
def update_poi(label, top_n):
    cells = load_csv(label, "cell_counts")
    poi = load_poi_cells()
    cats = load_poi_categories()
    if cells.empty or poi.empty:
        fig_msg = go.Figure()
        fig_msg.update_layout(title="No hay datos POI cargados o no se encontró cell_POIcat.csv")
        return fig_msg, go.Figure()
    merged = cells.merge(poi, on=["x", "y"], how="left")
    merged["total_poi"] = merged["total_poi"].fillna(0)
    sample = merged.copy()
    if len(sample) > 5000:
        sample = sample.sample(5000, random_state=7)
    fig_scatter = px.scatter(
        sample,
        x="total_poi",
        y="pings",
        log_y=True,
        hover_data=["x", "y"],
        title="Relación descriptiva: POI totales por celda vs pings"
    )
    fig_scatter.update_layout(xaxis_title="POI totales en la celda", yaxis_title="pings, escala log")
    if cats.empty:
        return fig_scatter, go.Figure()
    top_cats = cats.head(25).sort_values("total_poi")
    fig_cats = px.bar(top_cats, x="total_poi", y="category", orientation="h", title="Categorías POI más frecuentes en cell_POIcat.csv")
    fig_cats.update_layout(xaxis_title="recuento total de POI", yaxis_title="categoría")
    return fig_scatter, fig_cats


@app.callback(
    Output("user_pings_hist", "figure"),
    Output("user_cells_hist", "figure"),
    Output("home_ratio_hist", "figure"),
    Input("dataset", "value")
)
def update_user(label):
    users = load_csv(label, "user_counts")
    user_cells = load_csv(label, "user_cells")
    home = load_csv(label, "home_ratio")

    if not users.empty:
        fig_pings = px.histogram(users, x="pings", nbins=80, log_y=True, title="Distribución de pings por usuario")
        fig_pings.update_layout(xaxis_title="pings por usuario", yaxis_title="número de usuarios (log)")
    else:
        fig_pings = go.Figure()

    if not user_cells.empty:
        fig_cells = px.histogram(user_cells, x="unique_cells", nbins=80, log_y=True, title="Celdas únicas visitadas por usuario")
        fig_cells.update_layout(xaxis_title="celdas únicas", yaxis_title="número de usuarios (log)")
    else:
        fig_cells = go.Figure()

    if not home.empty:
        fig_home = px.histogram(home, x="home_ratio", nbins=60, title="Proporción de pings en la celda dominante del usuario")
        fig_home.update_layout(xaxis_title="pings en celda dominante / pings totales", yaxis_title="usuarios")
    else:
        fig_home = go.Figure()

    return fig_pings, fig_cells, fig_home


@app.callback(
    Output("rg_box", "figure"),
    Output("rg_violin", "figure"),
    Input("dataset", "value")
)
def update_emergency(label):
    rg = load_csv(label, "rg")
    if rg.empty:
        return go.Figure(), go.Figure()
    rg = rg[rg["pings"] >= 5].copy()
    if "Dataset 2" not in label:
        fig = px.box(rg, x="period", y="rg_km", points=False, title="Radio de giro por periodo (este análisis es más útil en Dataset 2)")
        return fig, go.Figure()
    order = ["BAU días 0-59", "Emergencia días 60-74"]
    fig_box = px.box(rg, x="period", y="rg_km", category_orders={"period": order}, points=False, title="Dataset 2: radio de giro BAU vs emergencia")
    fig_box.update_layout(xaxis_title="periodo", yaxis_title="radio de giro aproximado (km)")
    fig_v = px.violin(rg, x="period", y="rg_km", category_orders={"period": order}, box=True, points=False, title="Distribución del radio de giro por periodo")
    fig_v.update_layout(xaxis_title="periodo", yaxis_title="radio de giro aproximado (km)")
    return fig_box, fig_v


@app.callback(
    Output("hypothesis_table", "data"),
    Output("hypothesis_table", "columns"),
    Input("dataset", "value")
)
def update_hypothesis(label):
    df = hypothesis_table(label)
    return df.to_dict("records"), [{"name": c, "id": c} for c in df.columns]


if __name__ == "__main__":
    app.run(debug=True)
