import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output

from yjmob_analytics import (
    prepare_all_analytics,
    compute_mobility_segments,
    compute_emergency_delta,
    compute_poi_affinity,
    compute_spatial_concentration,
)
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
    prepare_all_analytics()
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

    # ── Iteración 1: Perfiles de movilidad ────────────────────────────────
    @app.callback(
        Output("segment_scatter", "figure"),
        Output("segment_bar", "figure"),
        Output("entropy_hist", "figure"),
        Output("entropy_status", "children"),
        Output("temporal_type_bar", "figure"),
        Output("peak_hour_hist", "figure"),
        Input("dataset", "value"),
    )
    def update_iteration1(label):
        from yjmob_data import CACHE_DIR, tag

        segs = compute_mobility_segments(label)

        # ── segment scatter ──
        if not segs.empty:
            fig_scatter = px.scatter(
                segs, x="rg_km", y="home_ratio", color="segment",
                opacity=0.5,
                labels={"rg_km": "Radio de giro (km)", "home_ratio": "Ratio celda dominante"},
                title="Segmentación de movilidad: radio de giro vs proporción en celda dominante",
                category_orders={"segment": ["Anclado", "Rutinario", "Activo", "Nomade"]},
            )
            fig_scatter.update_traces(marker_size=4)
        else:
            fig_scatter = go.Figure().update_layout(title="Sin datos de segmentación")

        # ── segment bar ──
        if not segs.empty:
            counts = segs["segment"].value_counts().reset_index()
            counts.columns = ["segment", "usuarios"]
            order = ["Anclado", "Rutinario", "Activo", "Nomade"]
            counts["segment"] = pd.Categorical(counts["segment"], categories=order, ordered=True)
            counts = counts.sort_values("segment")
            fig_seg_bar = px.bar(
                counts, x="segment", y="usuarios", color="segment",
                title="Distribución de arquetipos de movilidad",
                labels={"segment": "Arquetipo", "usuarios": "Número de usuarios"},
            )
        else:
            fig_seg_bar = go.Figure()

        # ── entropy histogram (only if precomputed) ──
        ent_path = os.path.join(CACHE_DIR, f"{tag(label)}_entropy.csv")
        if os.path.exists(ent_path):
            ent = pd.read_csv(ent_path)
            fig_ent = px.histogram(
                ent, x="entropy_norm", nbins=60,
                title="Distribución de entropía normalizada de ubicación por usuario",
                labels={"entropy_norm": "Entropía normalizada H / log₂(n_celdas)"},
            )
            fig_ent.update_layout(yaxis_title="usuarios")
            ent_status = f"Entropía calculada para {len(ent):,} usuarios."
        else:
            fig_ent = go.Figure().update_layout(
                title="Entropía no calculada aún",
                annotations=[{"text": "Ejecuta prepare_chunk_analytics(label) para generar este análisis.",
                               "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5,
                               "showarrow": False, "font": {"size": 14}}],
            )
            ent_status = "Entropía pendiente: llama a prepare_chunk_analytics(label) en la terminal."

        # ── temporal profile ──
        temp_path = os.path.join(CACHE_DIR, f"{tag(label)}_temporal_profile.csv")
        if os.path.exists(temp_path):
            temp = pd.read_csv(temp_path)
            t_counts = temp["activity_type"].value_counts().reset_index()
            t_counts.columns = ["tipo", "usuarios"]
            order_t = ["Nocturno", "Madrugador", "Diurno", "Vespertino"]
            t_counts["tipo"] = pd.Categorical(t_counts["tipo"], categories=order_t, ordered=True)
            t_counts = t_counts.sort_values("tipo")
            fig_ttype = px.bar(
                t_counts, x="tipo", y="usuarios", color="tipo",
                title="Perfil de actividad temporal por usuario",
                labels={"tipo": "Tipo de actividad", "usuarios": "Número de usuarios"},
            )
            fig_phour = px.histogram(
                temp, x="peak_hour", nbins=24,
                title="Distribución de hora pico de actividad por usuario",
                labels={"peak_hour": "Hora pico (0–23)"},
            )
            fig_phour.update_layout(yaxis_title="usuarios")
        else:
            fig_ttype = go.Figure().update_layout(title="Perfil temporal pendiente")
            fig_phour = go.Figure().update_layout(title="Hora pico pendiente")

        return fig_scatter, fig_seg_bar, fig_ent, ent_status, fig_ttype, fig_phour

    # ── Iteración 2: Emergencia Δ y POI ──────────────────────────────────
    @app.callback(
        Output("delta_rg_hist", "figure"),
        Output("response_type_bar", "figure"),
        Output("rg_bau_vs_emg", "figure"),
        Output("poi_affinity_bar", "figure"),
        Output("gini_table", "data"),
        Output("gini_table", "columns"),
        Input("dataset", "value"),
    )
    def update_iteration2(label):
        delta = compute_emergency_delta(label)

        # ── delta RG histogram ──
        if not delta.empty:
            fig_dhist = px.histogram(
                delta, x="delta_rg_pct", nbins=60,
                title="Distribución del cambio porcentual en radio de giro (BAU → Emergencia)",
                labels={"delta_rg_pct": "Δ RG (%)"},
            )
            fig_dhist.add_vline(x=0, line_dash="dash", line_color="red")
            fig_dhist.update_layout(yaxis_title="usuarios")
        else:
            fig_dhist = go.Figure().update_layout(
                title="Sin datos de emergencia (requiere Dataset 2)"
            )

        # ── response type bar ──
        if not delta.empty:
            r_counts = delta["response_type"].value_counts().reset_index()
            r_counts.columns = ["tipo", "usuarios"]
            order_r = ["Contractor", "Estable", "Expander", "Indeterminado"]
            r_counts["tipo"] = pd.Categorical(r_counts["tipo"], categories=order_r, ordered=True)
            r_counts = r_counts.sort_values("tipo")
            fig_rtype = px.bar(
                r_counts, x="tipo", y="usuarios", color="tipo",
                color_discrete_map={"Contractor": "#e74c3c", "Estable": "#3498db",
                                    "Expander": "#2ecc71", "Indeterminado": "#95a5a6"},
                title="Clasificación de respuesta individual a la emergencia",
                labels={"tipo": "Tipo de respuesta", "usuarios": "Número de usuarios"},
            )
        else:
            fig_rtype = go.Figure()

        # ── BAU vs Emergency scatter ──
        if not delta.empty:
            sample = delta if len(delta) <= 5000 else delta.sample(5000, random_state=42)
            fig_scatter2 = px.scatter(
                sample, x="rg_bau", y="rg_emergency", color="response_type",
                opacity=0.5,
                color_discrete_map={"Contractor": "#e74c3c", "Estable": "#3498db",
                                    "Expander": "#2ecc71", "Indeterminado": "#95a5a6"},
                title="Radio de giro: BAU vs Emergencia por usuario",
                labels={"rg_bau": "RG BAU (km)", "rg_emergency": "RG Emergencia (km)"},
            )
            fig_scatter2.update_traces(marker_size=4)
            max_rg = max(delta["rg_bau"].max(), delta["rg_emergency"].max())
            fig_scatter2.add_shape(type="line", x0=0, y0=0, x1=max_rg, y1=max_rg,
                                   line={"dash": "dash", "color": "gray"})
        else:
            fig_scatter2 = go.Figure()

        # ── POI affinity bar ──
        poi_aff = compute_poi_affinity(label)
        if not poi_aff.empty:
            fig_poi = px.bar(
                poi_aff.sort_values("score_ponderado"),
                x="score_ponderado", y="tema_poi", orientation="h",
                title="Afinidad POI ponderada por pings (Iteración 2 – Algoritmo 5)",
                labels={"score_ponderado": "Score ponderado", "tema_poi": "Tema POI"},
            )
        else:
            fig_poi = go.Figure().update_layout(title="Sin datos POI")

        # ── Gini table ──
        gini_df = compute_spatial_concentration(label)
        if not gini_df.empty:
            gini_data = gini_df.to_dict("records")
            gini_cols = [{"name": c, "id": c} for c in gini_df.columns]
        else:
            gini_data, gini_cols = [], []

        return fig_dhist, fig_rtype, fig_scatter2, fig_poi, gini_data, gini_cols

    # ── Análisis Semanal ──────────────────────────────────────────────────
    @app.callback(
        Output("weekly_activity_line", "figure"),
        Output("weekly_mobility_line", "figure"),
        Output("weekly_bau_vs_emerg_bar", "figure"),
        Input("dataset", "value")
    )
    def update_weekly_charts(label):
        summary = load_csv(label, "weekly_summary")
        if summary.empty:
            return go.Figure(), go.Figure(), go.Figure()
            
        # 1. Actividad Semanal
        fig_act = go.Figure()
        fig_act.add_trace(go.Scatter(x=summary["week"], y=summary["pings"], mode="lines+markers", name="Pings total"))
        fig_act.add_trace(go.Scatter(x=summary["week"], y=summary["active_users"], mode="lines+markers", name="Usuarios activos", yaxis="y2"))
        fig_act.update_layout(
            title="Evolución semanal: Pings y Usuarios Activos",
            xaxis={"title": "Semana", "tickmode": "linear", "tick0": 1, "dtick": 1},
            yaxis={"title": "Pings totales"},
            yaxis2={"title": "Usuarios activos", "overlaying": "y", "side": "right"},
            hovermode="x unified",
            legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1}
        )
        
        # 2. Métricas de Movilidad
        fig_mob = go.Figure()
        fig_mob.add_trace(go.Scatter(x=summary["week"], y=summary["avg_cells_per_user"], mode="lines+markers", name="Celdas únicas promedio", line={"color": "#2ecc71"}))
        fig_mob.add_trace(go.Scatter(x=summary["week"], y=summary["avg_rg_km"], mode="lines+markers", name="Radio de giro promedio (km)", yaxis="y2", line={"color": "#e67e22"}))
        fig_mob.update_layout(
            title="Evolución semanal: Métricas de Movilidad Promedio por Usuario",
            xaxis={"title": "Semana", "tickmode": "linear", "tick0": 1, "dtick": 1},
            yaxis={"title": "Celdas únicas por usuario"},
            yaxis2={"title": "Radio de giro (km)", "overlaying": "y", "side": "right"},
            hovermode="x unified",
            legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1}
        )
        
        # 3. Comparación BAU vs Emergencia
        fig_comp = go.Figure()
        if "Dataset 2" in label:
            bau_df = summary[summary["week"].between(1, 8)]
            emg_df = summary[summary["week"].between(10, 11)]
            
            if not bau_df.empty and not emg_df.empty:
                bau_cells = bau_df["avg_cells_per_user"].mean()
                emg_cells = emg_df["avg_cells_per_user"].mean()
                bau_rg = bau_df["avg_rg_km"].mean()
                emg_rg = emg_df["avg_rg_km"].mean()
                
                pct_cells = 100 * (emg_cells - bau_cells) / bau_cells
                pct_rg = 100 * (emg_rg - bau_rg) / bau_rg
                
                fig_comp.add_trace(go.Bar(
                    x=["Celdas Únicas", "Radio de Giro (km)"],
                    y=[bau_cells, bau_rg],
                    name="BAU (Semanas 1-8)",
                    marker_color="#3498db"
                ))
                fig_comp.add_trace(go.Bar(
                    x=["Celdas Únicas", "Radio de Giro (km)"],
                    y=[emg_cells, emg_rg],
                    name="Emergencia (Semanas 10-11)",
                    marker_color="#e74c3c"
                ))
                
                fig_comp.update_layout(
                    title=f"Comparación BAU vs Emergencia: Celdas Únicas ({pct_cells:+.1f}%) y RG ({pct_rg:+.1f}%)",
                    barmode="group",
                    yaxis={"title": "Valor promedio"},
                    hovermode="x unified"
                )
        else:
            fig_comp.update_layout(
                title="Comparación BAU vs Emergencia (Requiere Dataset 2)",
                annotations=[{"text": "Este análisis comparativo de periodos solo está disponible en el Dataset 2.",
                               "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5,
                               "showarrow": False, "font": {"size": 14}}]
            )
            
        return fig_act, fig_mob, fig_comp

    @app.callback(
        Output("weekly_spatial_heatmap", "figure"),
        Input("dataset", "value"),
        Input("weekly_map_selector", "value")
    )
    def update_weekly_heatmap(label, week):
        spatial = load_csv(label, "weekly_spatial")
        if spatial.empty:
            return go.Figure()
            
        sub = spatial[spatial["week"] == int(week)]
        if sub.empty:
            fig = go.Figure()
            fig.update_layout(title=f"Sin datos espaciales para la Semana {week}")
            return fig
            
        grid = sub.pivot_table(index="y", columns="x", values="pings", aggfunc="sum", fill_value=0)
        fig_map = px.imshow(np.log1p(grid), origin="lower", aspect="equal", title=f"Mapa de calor espacial: Semana {week} log(1+pings)")
        fig_map.update_layout(xaxis_title="x", yaxis_title="y")
        return fig_map


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
