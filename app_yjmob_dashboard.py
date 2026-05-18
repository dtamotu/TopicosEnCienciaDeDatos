import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output

from yjmob_data import (
    EXCLUDE_DAY_27_DEFAULT,
    apply_day_filter,
    available_labels,
    day27_diagnosis,
    hypothesis_table,
    load_csv,
    load_poi_categories,
    load_poi_cells,
    make_summary_table,
    prepare_all,
)
from yjmob_layout import create_layout


MISSING_DATA_MESSAGE = (
    "No encontré los CSV. Coloca este archivo .py en la misma carpeta que "
    "yjmob100k-dataset1.csv, yjmob100k-dataset2.csv, cell_POIcat.csv y "
    "POI_datacategories.csv."
)


def create_app():
    prepare_all()
    labels = available_labels()
    if not labels:
        raise FileNotFoundError(MISSING_DATA_MESSAGE)

    app = Dash(__name__)
    app.title = "YJMob100K EDA Dashboard"
    app.layout = create_layout(labels, EXCLUDE_DAY_27_DEFAULT)
    register_callbacks(app)
    return app


def register_callbacks(app):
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
        exclude = "exclude27" in (exclude_values or [])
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


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
