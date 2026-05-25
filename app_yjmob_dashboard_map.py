import os
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, callback_context, html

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
    load_poi_categories_map,
    make_summary_table,
    prepare_all,
)
from yjmob_layout_map import create_layout


MISSING_DATA_MESSAGE = (
    "No encontré los CSV. Coloca este archivo .py en la misma carpeta que "
    "yjmob100k-dataset1.csv, yjmob100k-dataset2.csv, cell_POIcat.csv y "
    "POI_datacategories.csv."
)

# Cargar cell_POIcat.csv una sola vez al inicio en memoria para optimizar rendimiento
POI_DETAIL_DF = None
poi_detail_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cell_POIcat.csv")
if os.path.exists(poi_detail_path):
    try:
        POI_DETAIL_DF = pd.read_csv(poi_detail_path)
        from yjmob_data import norm_col
        cols_norm = {norm_col(c): c for c in POI_DETAIL_DF.columns}
        x_col = next((cols_norm[c] for c in ["x", "cell_x", "grid_x"] if c in cols_norm), POI_DETAIL_DF.columns[0])
        y_col = next((cols_norm[c] for c in ["y", "cell_y", "grid_y"] if c in cols_norm), POI_DETAIL_DF.columns[1])
        cat_col = next((cols_norm[c] for c in ["poi_category", "poicategory", "category"] if c in cols_norm), None)
        count_col = next((cols_norm[c] for c in ["poi_count", "poicount", "count"] if c in cols_norm), None)
        if not cat_col:
            cat_col = POI_DETAIL_DF.columns[2]
        if not count_col:
            count_col = POI_DETAIL_DF.columns[3]
        
        POI_DETAIL_DF = POI_DETAIL_DF.rename(columns={x_col: "x", y_col: "y", cat_col: "POIcategory", count_col: "POI_count"})
        POI_DETAIL_DF["x"] = pd.to_numeric(POI_DETAIL_DF["x"], errors="coerce").astype(int)
        POI_DETAIL_DF["y"] = pd.to_numeric(POI_DETAIL_DF["y"], errors="coerce").astype(int)
        POI_DETAIL_DF["POIcategory"] = pd.to_numeric(POI_DETAIL_DF["POIcategory"], errors="coerce").astype(int)
        POI_DETAIL_DF["POI_count"] = pd.to_numeric(POI_DETAIL_DF["POI_count"], errors="coerce").astype(int)
    except Exception as e:
        print(f"Error cargando POI detalles cell_POIcat.csv: {e}")


def create_app():
    prepare_all()
    prepare_all_analytics()
    labels = available_labels()
    if not labels:
        raise FileNotFoundError(MISSING_DATA_MESSAGE)

    app = Dash(__name__)
    app.title = "YJMob100K EDA Dashboard (Mapa Expandido)"
    app.layout = create_layout(labels, EXCLUDE_DAY_27_DEFAULT)
    register_callbacks(app)
    return app


def register_callbacks(app):
    def apply_premium_layout(fig, title=None):
        if not fig:
            return fig
        fig.update_layout(
            template="plotly_white",
            font={"family": "'Outfit', 'Inter', 'Segoe UI', sans-serif", "color": "#0f172a"},
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            margin={"t": 55, "b": 40, "l": 55, "r": 40},
        )
        if title:
            fig.update_layout(
                title={
                    "text": title,
                    "font": {"size": 15, "color": "#1e293b", "family": "'Outfit', 'Inter', sans-serif"},
                    "pad": {"t": 10}
                }
            )
        else:
            # Update existing title font
            if fig.layout.title and fig.layout.title.text:
                fig.update_layout(
                    title={
                        "font": {"size": 15, "color": "#1e293b", "family": "'Outfit', 'Inter', sans-serif"}
                    }
                )
        fig.update_xaxes(gridcolor="#f1f5f9", zerolinecolor="#e2e8f0")
        fig.update_yaxes(gridcolor="#f1f5f9", zerolinecolor="#e2e8f0")
        return fig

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
        Output("hypothesis_table", "data"),
        Output("hypothesis_table", "columns"),
        Input("dataset", "value")
    )
    def update_hypothesis(label):
        df = hypothesis_table(label)
        return df.to_dict("records"), [{"name": c, "id": c} for c in df.columns]

    @app.callback(
        Output("gini_table", "data"),
        Output("gini_table", "columns"),
        Input("dataset", "value")
    )
    def update_gini(label):
        gini_df = compute_spatial_concentration(label)
        if not gini_df.empty:
            return gini_df.to_dict("records"), [{"name": c, "id": c} for c in gini_df.columns]
        return [], []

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
        fig_act.add_trace(go.Scatter(
            x=summary["week"], y=summary["pings"], 
            mode="lines+markers", name="Pings total",
            line=dict(color="#4f46e5", width=3),
            marker=dict(size=8)
        ))
        fig_act.add_trace(go.Scatter(
            x=summary["week"], y=summary["active_users"], 
            mode="lines+markers", name="Usuarios activos", 
            yaxis="y2",
            line=dict(color="#10b981", width=3),
            marker=dict(size=8)
        ))
        fig_act.update_layout(
            title="Evolución Semanal de Conexiones y Participación de Usuarios",
            xaxis={"title": "Semana", "tickmode": "linear", "tick0": 1, "dtick": 1},
            yaxis={"title": "Pings totales"},
            yaxis2={"title": "Usuarios activos", "overlaying": "y", "side": "right"},
            hovermode="x unified",
            legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1}
        )
        apply_premium_layout(fig_act)
        
        # 2. Métricas de Movilidad
        fig_mob = go.Figure()
        fig_mob.add_trace(go.Scatter(
            x=summary["week"], y=summary["avg_cells_per_user"], 
            mode="lines+markers", name="Celdas únicas promedio", 
            line=dict(color="#f59e0b", width=3),
            marker=dict(size=8)
        ))
        fig_mob.add_trace(go.Scatter(
            x=summary["week"], y=summary["avg_rg_km"], 
            mode="lines+markers", name="Radio de giro promedio (km)", 
            yaxis="y2", 
            line=dict(color="#ef4444", width=3),
            marker=dict(size=8)
        ))
        fig_mob.update_layout(
            title="Tendencia Semanal de Dispersión (Radio de Giro) y Cobertura (Celdas)",
            xaxis={"title": "Semana", "tickmode": "linear", "tick0": 1, "dtick": 1},
            yaxis={"title": "Celdas únicas por usuario"},
            yaxis2={"title": "Radio de giro (km)", "overlaying": "y", "side": "right"},
            hovermode="x unified",
            legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1}
        )
        apply_premium_layout(fig_mob)
        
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
                    name="Usual (Semanas 1-8)",
                    marker_color="#64748b"
                ))
                fig_comp.add_trace(go.Bar(
                    x=["Celdas Únicas", "Radio de Giro (km)"],
                    y=[emg_cells, emg_rg],
                    name="Emergencia (Semanas 10-11)",
                    marker_color="#f43f5e"
                ))
                
                fig_comp.update_layout(
                    title=f"Comparativa de Movilidad: Periodo Regular vs Emergencia (Celdas {pct_cells:+.1f}%, RG {pct_rg:+.1f}%)",
                    barmode="group",
                    yaxis={"title": "Valor promedio"},
                    hovermode="x unified"
                )
        else:
            fig_comp.update_layout(
                title="Comparativa Regular vs Emergencia (Requiere Dataset 2)",
                annotations=[{"text": "Este análisis comparativo de periodos solo está disponible en el Dataset 2.",
                               "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5,
                               "showarrow": False, "font": {"size": 14}}]
            )
        apply_premium_layout(fig_comp)
            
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
            apply_premium_layout(fig)
            return fig
            
        grid = sub.pivot_table(index="y", columns="x", values="pings", aggfunc="sum", fill_value=0)
        fig_map = px.imshow(
            np.log1p(grid), 
            origin="lower", 
            aspect="equal", 
            title=f"Distribución Espacial de Conexiones en la Semana {week} (log)",
            color_continuous_scale="dense"
        )
        fig_map.update_layout(xaxis_title="Coordenada X (Este-Oeste)", yaxis_title="Coordenada Y (Norte-Sur)")
        apply_premium_layout(fig_map)
        return fig_map

    # ── Dashboard Centralizado e Interactivo (Cross-Filtering) ───────────
    @app.callback(
        Output("current_filters", "data"),
        Input("cross_daily_line", "clickData"),
        Input("cross_segment_bar", "clickData"),
        Input("cross_response_type_bar", "clickData"),
        Input("reset_filters_btn", "n_clicks"),
        Input("dataset", "value"),
        State("current_filters", "data")
    )
    def update_filter_state(click_day, click_seg, click_emg, n_clicks, label, current_data):
        if not callback_context.triggered:
            return {"day": None, "segment": None, "response_type": None}
            
        trigger_id = callback_context.triggered[0]["prop_id"].split(".")[0]
        
        # Reset if reset button clicked or dataset changed
        if trigger_id == "reset_filters_btn" or trigger_id == "dataset":
            return {"day": None, "segment": None, "response_type": None}
            
        state = {"day": None, "segment": None, "response_type": None}
        
        if trigger_id == "cross_daily_line" and click_day:
            day_val = click_day["points"][0]["x"]
            try:
                state["day"] = int(day_val)
            except ValueError:
                pass
        elif trigger_id == "cross_segment_bar" and click_seg:
            state["segment"] = str(click_seg["points"][0]["x"])
        elif trigger_id == "cross_response_type_bar" and click_emg:
            state["response_type"] = str(click_emg["points"][0]["x"])
            
        return state

    @app.callback(
        Output("active_filters_indicator", "children"),
        Output("kpi_pings", "children"),
        Output("kpi_users", "children"),
        Output("kpi_cells", "children"),
        Output("kpi_rg", "children"),
        Output("cross_daily_line", "figure"),
        Output("cross_spatial_heatmap", "figure"),
        Output("cross_segment_bar", "figure"),
        Output("cross_timeslot_bar", "figure"),
        Output("cross_response_type_bar", "figure"),
        Output("cross_poi_categories_bar", "figure"),
        Input("current_filters", "data"),
        Input("dataset", "value"),
        Input("exclude27", "value")
    )
    def update_centralized_dashboard(filters, label, exclude_values):
        if not filters:
            filters = {}
        exclude = "exclude27" in (exclude_values or [])
        
        # Load necessary global files
        daily = apply_day_filter(load_csv(label, "daily"), exclude)
        timeslot = load_csv(label, "timeslot")
        cell_counts = load_csv(label, "cell_counts")
        user_counts = load_csv(label, "user_counts")
        user_cells = load_csv(label, "user_cells")
        rg = load_csv(label, "rg")
        
        # Extract active filter
        day_f = filters.get("day")
        seg_f = filters.get("segment")
        emg_f = filters.get("response_type")
        
        colors = {
            "pings": "#4f46e5",    # Indigo
            "users": "#10b981",    # Emerald
            "cells": "#f59e0b",    # Amber
            "rg": "#ef4444"        # Red/Rose
        }
        
        # Initialize KPI default values
        kpi_pings_val = daily["pings"].sum() if not daily.empty else 0
        kpi_users_val = len(user_counts)
        kpi_cells_val = user_cells["unique_cells"].mean() if not user_cells.empty else 0.0
        kpi_rg_val = rg[rg["period"].str.contains("BAU", na=False)]["rg_km"].mean() if not rg.empty else 0.0
        
        indicator_text = "Filtro activo: Ninguno (Vista Global de la Población)"
        
        # Determine filtered tables
        # A. DAILY DATA
        daily_df = daily.copy()
        highlight_day = None
        
        if day_f is not None:
            indicator_text = f"Filtro activo: Día Seleccionado = {day_f}"
            highlight_day = day_f
            day_data = daily[daily["day"] == day_f]
            if not day_data.empty:
                kpi_pings_val = day_data["pings"].iloc[0]
                kpi_users_val = day_data["active_users"].iloc[0]
            else:
                kpi_pings_val = 0
                kpi_users_val = 0
            kpi_cells_val = "N/D (Solo vista agregada)"
            kpi_rg_val = "N/D (Solo vista agregada)"
            
        elif seg_f is not None:
            indicator_text = f"Filtro activo: Arquetipo de Movilidad = {seg_f}"
            seg_daily = apply_day_filter(load_csv(label, "segment_daily"), exclude)
            if not seg_daily.empty:
                daily_df = seg_daily[seg_daily["segment"] == seg_f].copy()
                kpi_pings_val = daily_df["pings"].sum()
                
                # Fetch users count and metrics for this segment
                segs = load_csv(label, "mobility_segments")
                if not segs.empty:
                    sub_segs = segs[segs["segment"] == seg_f]
                    kpi_users_val = len(sub_segs)
                    kpi_cells_val = sub_segs["unique_cells"].mean()
                    kpi_rg_val = sub_segs["rg_km"].mean()
                    
        elif emg_f is not None:
            indicator_text = f"Filtro activo: Respuesta a la Emergencia = {emg_f}"
            emg_daily = apply_day_filter(load_csv(label, "response_daily"), exclude)
            if not emg_daily.empty:
                daily_df = emg_daily[emg_daily["response_type"] == emg_f].copy()
                kpi_pings_val = daily_df["pings"].sum()
                
                # Fetch users count and metrics for this response
                emg_delta = load_csv(label, "emergency_delta")
                if not emg_delta.empty:
                    sub_emg = emg_delta[emg_delta["response_type"] == emg_f]
                    kpi_users_val = len(sub_emg)
                    kpi_rg_val = sub_emg["rg_bau"].mean()
                    sub_cells = user_cells.merge(sub_emg[["user_id"]], on="user_id")
                    kpi_cells_val = sub_cells["unique_cells"].mean() if not sub_cells.empty else 0.0
                    
        # Format KPI outputs
        kpi_pings_out = f"{kpi_pings_val:,}" if isinstance(kpi_pings_val, (int, float, np.integer)) else kpi_pings_val
        kpi_users_out = f"{kpi_users_val:,}" if isinstance(kpi_users_val, (int, float, np.integer)) else kpi_users_val
        kpi_cells_out = f"{kpi_cells_val:.2f}" if isinstance(kpi_cells_val, (int, float, np.floating)) else kpi_cells_val
        kpi_rg_out = f"{kpi_rg_val:.2f} km" if isinstance(kpi_rg_val, (int, float, np.floating)) else kpi_rg_val
        
        # B. SPATIAL HEATMAP
        spatial_df = cell_counts.copy()
        if day_f is not None:
            day_cells = load_csv(label, "day_cell_counts")
            if not day_cells.empty:
                spatial_df = day_cells[day_cells["day"] == day_f].copy()
        elif seg_f is not None:
            seg_cells = load_csv(label, "segment_cell_counts")
            if not seg_cells.empty:
                spatial_df = seg_cells[seg_cells["segment"] == seg_f].copy()
        elif emg_f is not None:
            emg_cells = load_csv(label, "response_cell_counts")
            if not emg_cells.empty:
                spatial_df = emg_cells[emg_cells["response_type"] == emg_f].copy()
                
        if not spatial_df.empty:
            grid = spatial_df.pivot_table(index="y", columns="x", values="pings", aggfunc="sum", fill_value=0)
            fig_map = px.imshow(
                np.log1p(grid), 
                origin="lower", 
                aspect="equal", 
                title="Distribución y Densidad Espacial de la Movilidad",
                color_continuous_scale="dense"
            )
            fig_map.update_layout(xaxis_title="Coordenada X (Este-Oeste)", yaxis_title="Coordenada Y (Norte-Sur)", margin={"t": 35, "b": 10, "l": 10, "r": 10})
            apply_premium_layout(fig_map)
        else:
            fig_map = go.Figure().update_layout(title="Sin datos espaciales")
            apply_premium_layout(fig_map)
            
        # C. TEMPORAL DAILY LINE CHART
        fig_daily = go.Figure()
        if not daily_df.empty:
            fig_daily.add_trace(go.Scatter(
                x=daily_df["day"], y=daily_df["pings"], 
                mode="markers+lines", name="Registros (Pings)", 
                line={"color": colors["pings"], "width": 3},
                marker={"size": 6}
            ))
            if "active_users" in daily_df.columns:
                fig_daily.add_trace(go.Scatter(
                    x=daily_df["day"], y=daily_df["active_users"], 
                    mode="markers+lines", name="Usuarios activos", 
                    yaxis="y2", 
                    line={"color": colors["users"], "width": 3},
                    marker={"size": 6}
                ))
            
            if highlight_day is not None and highlight_day in set(daily_df["day"]):
                y_val = daily_df.loc[daily_df["day"] == highlight_day, "pings"].iloc[0]
                fig_daily.add_trace(go.Scatter(x=[highlight_day], y=[y_val], mode="markers", marker={"size": 14, "symbol": "diamond", "color": "#ef4444"}, name="Día seleccionado"))
                
        fig_daily.update_layout(
            title="Evolución Diaria de Conexiones y Actividad de Usuarios",
            xaxis_title="Día de Observación",
            yaxis_title="Volumen de Pings",
            yaxis2={"title": "Usuarios Activos", "overlaying": "y", "side": "right"},
            hovermode="x unified",
            margin={"t": 35, "b": 35, "l": 40, "r": 40},
            legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1}
        )
        apply_premium_layout(fig_daily)
        
        # D. MOBILITY SEGMENTS BAR CHART
        segs_global = load_csv(label, "mobility_segments")
        fig_seg = go.Figure()
        if not segs_global.empty:
            counts = segs_global["segment"].value_counts().reset_index()
            counts.columns = ["segment", "usuarios"]
            order = ["Anclado", "Rutinario", "Activo", "Nomade"]
            counts["segment"] = pd.Categorical(counts["segment"], categories=order, ordered=True)
            counts = counts.sort_values("segment")
            
            if seg_f is not None:
                color_seq = ["#4f46e5" if s == seg_f else "#cbd5e1" for s in order]
            else:
                color_seq = ["#64748b", "#3b82f6", "#10b981", "#f59e0b"]
                
            fig_seg = px.bar(
                counts, x="segment", y="usuarios",
                title="Distribución de Usuarios según Arquetipo de Movilidad",
                color="segment",
                category_orders={"segment": order},
                color_discrete_sequence=color_seq
            )
            fig_seg.update_layout(xaxis_title="Arquetipo", yaxis_title="Usuarios", showlegend=False, margin={"t": 35, "b": 35, "l": 40, "r": 20})
            apply_premium_layout(fig_seg)
            
        # E. TIMESLOT BAR CHART
        timeslot_df = timeslot.copy()
        if seg_f is not None:
            seg_ts = load_csv(label, "segment_timeslot")
            if not seg_ts.empty:
                timeslot_df = seg_ts[seg_ts["segment"] == seg_f].copy()
                timeslot_df["hora"] = timeslot_df["timeslot"].apply(lambda t: f"{int(t)//2:02d}:{'30' if int(t)%2 else '00'}")
                
        if not timeslot_df.empty:
            fig_ts = px.bar(timeslot_df, x="hora", y="pings", title="Patrón Horario de Conexiones (Intervalos de 30m)", color_discrete_sequence=["#3b82f6"])
        else:
            fig_ts = go.Figure()
        fig_ts.update_layout(xaxis_title="Bloque Horario (Intervalos de 30m)", yaxis_title="Volumen de Pings", margin={"t": 35, "b": 35, "l": 40, "r": 20})
        apply_premium_layout(fig_ts)
        
        # F. EMERGENCY RESPONSE TYPE BAR CHART
        fig_emg = go.Figure()
        if "Dataset 2" in label:
            emg_global = load_csv(label, "emergency_delta")
            if not emg_global.empty:
                r_counts = emg_global["response_type"].value_counts().reset_index()
                r_counts.columns = ["tipo", "usuarios"]
                order_r = ["Contractor", "Estable", "Expander", "Indeterminado"]
                r_counts["tipo"] = pd.Categorical(r_counts["tipo"], categories=order_r, ordered=True)
                r_counts = r_counts.sort_values("tipo")
                
                if emg_f is not None:
                    color_seq_r = ["#ef4444" if t == emg_f else "#cbd5e1" for t in order_r]
                else:
                    color_seq_r = ["#ef4444", "#10b981", "#3b82f6", "#94a3b8"]
                    
                fig_emg = px.bar(
                    r_counts, x="tipo", y="usuarios",
                    title="Distribución del Tipo de Respuesta a la Emergencia",
                    color="tipo",
                    category_orders={"tipo": order_r},
                    color_discrete_sequence=color_seq_r
                )
                fig_emg.update_layout(xaxis_title="Tipo de Respuesta (Δ Radio Giro)", yaxis_title="Usuarios", showlegend=False, margin={"t": 35, "b": 35, "l": 40, "r": 20})
                fig_emg = apply_premium_layout(fig_emg)
        else:
            fig_emg.update_layout(
                title="Respuesta a la Emergencia (Requiere Dataset 2)",
                annotations=[{
                    "text": "Esta dimensión solo está disponible en el Dataset 2.",
                    "xref": "paper", "yref": "paper", "x": 0.5, "y": 0.5,
                    "showarrow": False, "font": {"size": 13, "color": "#7f8c8d"}
                }],
                margin={"t": 35, "b": 35, "l": 20, "r": 20}
            )
            fig_emg = apply_premium_layout(fig_emg)
            
        # G. POI CATEGORIES BAR CHART
        fig_poi = go.Figure()
        poi_detail_path_local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cell_POIcat.csv")
        if os.path.exists(poi_detail_path_local) and not spatial_df.empty:
            try:
                # Utilizamos el DataFrame pre-cargado si es posible para optimizar el filtrado de POIs
                global POI_DETAIL_DF
                if POI_DETAIL_DF is not None:
                    poi_df = POI_DETAIL_DF
                else:
                    poi_df = pd.read_csv(poi_detail_path_local)
                    from yjmob_data import norm_col
                    cols_norm = {norm_col(c): c for c in poi_df.columns}
                    x_col = next((cols_norm[c] for c in ["x", "cell_x", "grid_x"] if c in cols_norm), poi_df.columns[0])
                    y_col = next((cols_norm[c] for c in ["y", "cell_y", "grid_y"] if c in cols_norm), poi_df.columns[1])
                    cat_col = next((cols_norm[c] for c in ["poi_category", "poicategory", "category"] if c in cols_norm), None)
                    count_col = next((cols_norm[c] for c in ["poi_count", "poicount", "count"] if c in cols_norm), None)
                    if not cat_col:
                        cat_col = poi_df.columns[2]
                    if not count_col:
                        count_col = poi_df.columns[3]
                    poi_df = poi_df.rename(columns={x_col: "x", y_col: "y", cat_col: "POIcategory", count_col: "POI_count"})
                
                merged = spatial_df.merge(poi_df, on=["x", "y"], how="inner")
                if not merged.empty:
                    total_pings = merged["pings"].sum()
                    if total_pings > 0:
                        merged["weighted_val"] = merged["POI_count"] * merged["pings"]
                        grouped = merged.groupby("POIcategory")["weighted_val"].sum() / total_pings
                        
                        from yjmob_data import load_poi_categories_map
                        cat_map = load_poi_categories_map()
                        
                        weighted_df = pd.DataFrame([
                            {"category": cat_map.get(str(cat_id), f"Categoría {cat_id}"), "total_poi": val}
                            for cat_id, val in grouped.items()
                        ])
                        
                        top_cats = weighted_df.sort_values("total_poi", ascending=False).head(15).sort_values("total_poi")
                        fig_poi = px.bar(
                            top_cats, x="total_poi", y="category", orientation="h", 
                            title="Afinidad y Preferencia por Categorías de Puntos de Interés (POI)",
                            color_discrete_sequence=["#10b981"]
                        )
                        fig_poi.update_layout(xaxis_title="Afinidad ponderada por pings", yaxis_title="Categorías de Puntos de Interés", margin={"t": 35, "b": 35, "l": 120, "r": 20})
                        apply_premium_layout(fig_poi)
            except Exception as e:
                fig_poi.update_layout(
                    title=f"Error cargando categorías POI: {str(e)}",
                    margin={"t": 35, "b": 35, "l": 20, "r": 20}
                )
                apply_premium_layout(fig_poi)
        else:
            fig_poi.update_layout(
                title="Categorías POI no disponibles",
                margin={"t": 35, "b": 35, "l": 20, "r": 20}
            )
            apply_premium_layout(fig_poi)
            
        return (
            indicator_text,
            kpi_pings_out,
            kpi_users_out,
            kpi_cells_out,
            kpi_rg_out,
            fig_daily,
            fig_map,
            fig_seg,
            fig_ts,
            fig_emg,
            fig_poi
        )

    # Callback dinámico para la celda clickeada
    @app.callback(
        Output("clicked_cell_poi_info", "children"),
        Output("clicked_cell_poi_table", "data"),
        Input("cross_spatial_heatmap", "clickData"),
        Input("current_filters", "data"),
        Input("dataset", "value"),
        Input("exclude27", "value")
    )
    def update_clicked_cell_pois(clickData, filters, label, exclude_values):
        # Determinar el disparador del callback
        trigger_id = None
        if callback_context.triggered:
            trigger_id = callback_context.triggered[0]["prop_id"].split(".")[0]

        if not clickData or trigger_id == "dataset":
            return html.Div(
                "Ninguna celda seleccionada. Haz clic en una celda del mapa anterior para inspeccionar sus Puntos de Interés (POI).",
                style={"color": "#64748b", "fontStyle": "italic"}
            ), []
            
        try:
            point = clickData["points"][0]
            x_click = int(point["x"])
            y_click = int(point["y"])
        except Exception:
            return html.Div("Error al leer las coordenadas de la celda seleccionada.", style={"color": "#ef4444"}), []
            
        # Obtener POIs para esta celda
        global POI_DETAIL_DF
        if POI_DETAIL_DF is not None and not POI_DETAIL_DF.empty:
            cell_pois = POI_DETAIL_DF[(POI_DETAIL_DF["x"] == x_click) & (POI_DETAIL_DF["y"] == y_click)]
        else:
            cell_pois = pd.DataFrame()
            
        # Obtener los pings activos bajo los filtros seleccionados
        exclude = "exclude27" in (exclude_values or [])
        cell_counts = load_csv(label, "cell_counts")
        
        day_f = filters.get("day") if filters else None
        seg_f = filters.get("segment") if filters else None
        emg_f = filters.get("response_type") if filters else None
        
        spatial_df = cell_counts.copy()
        if day_f is not None:
            day_cells = load_csv(label, "day_cell_counts")
            if not day_cells.empty:
                spatial_df = day_cells[day_cells["day"] == day_f].copy()
        elif seg_f is not None:
            seg_cells = load_csv(label, "segment_cell_counts")
            if not seg_cells.empty:
                spatial_df = seg_cells[seg_cells["segment"] == seg_f].copy()
        elif emg_f is not None:
            emg_cells = load_csv(label, "response_cell_counts")
            if not emg_cells.empty:
                spatial_df = emg_cells[emg_cells["response_type"] == emg_f].copy()
                
        # Buscar pings en la celda clickeada
        pings_val = 0
        if not spatial_df.empty:
            match = spatial_df[(spatial_df["x"] == x_click) & (spatial_df["y"] == y_click)]
            if not match.empty:
                pings_val = match["pings"].sum()
                
        # Estructurar los datos para la tabla de POIs
        cat_map = load_poi_categories_map()
        table_rows = []
        total_poi_in_cell = 0
        if not cell_pois.empty:
            total_poi_in_cell = cell_pois["POI_count"].sum()
            for row in cell_pois.itertuples(index=False):
                cat_id = str(row.POIcategory)
                count = int(row.POI_count)
                cat_name = cat_map.get(cat_id, f"Categoría {cat_id}")
                pct = (count / total_poi_in_cell * 100) if total_poi_in_cell > 0 else 0
                table_rows.append({
                    "category": cat_name,
                    "count": count,
                    "percentage": f"{pct:.1f}%"
                })
                
            # Ordenar por conteo de mayor a menor
            table_rows = sorted(table_rows, key=lambda val: val["count"], reverse=True)
            
        # Crear la estructura de visualización de información de la celda
        if total_poi_in_cell == 0:
            info_html = html.Div([
                html.Div([
                    html.Span("📍 Celda Seleccionada: ", style={"fontWeight": "700", "color": "#1e293b"}),
                    html.Span(f"X={x_click}, Y={y_click}", style={"color": "#4f46e5", "fontWeight": "700"}),
                ], style={"fontSize": "15px", "marginBottom": "6px"}),
                html.Div([
                    html.Span("📊 Actividad actual: ", style={"fontWeight": "600"}),
                    html.Span(f"{pings_val:,} pings ", style={"fontWeight": "700", "color": "#10b981"}),
                    html.Span("bajo los filtros activos.", style={"color": "#64748b"}),
                ], style={"fontSize": "13px", "marginBottom": "6px"}),
                html.Div([
                    html.Span("🏢 Puntos de Interés: ", style={"fontWeight": "600"}),
                    html.Span("No hay POIs registrados en esta celda.", style={"color": "#ef4444", "fontWeight": "600"}),
                ], style={"fontSize": "13px"})
            ])
        else:
            info_html = html.Div([
                html.Div([
                    html.Span("📍 Celda Seleccionada: ", style={"fontWeight": "700", "color": "#1e293b"}),
                    html.Span(f"X={x_click}, Y={y_click}", style={"color": "#4f46e5", "fontWeight": "700"}),
                ], style={"fontSize": "15px", "marginBottom": "6px"}),
                html.Div([
                    html.Span("📊 Actividad actual: ", style={"fontWeight": "600"}),
                    html.Span(f"{pings_val:,} pings ", style={"fontWeight": "700", "color": "#10b981"}),
                    html.Span("bajo los filtros activos.", style={"color": "#64748b"}),
                ], style={"fontSize": "13px", "marginBottom": "6px"}),
                html.Div([
                    html.Span("🏢 Puntos de Interés: ", style={"fontWeight": "600"}),
                    html.Span(f"{total_poi_in_cell} POIs ", style={"fontWeight": "700", "color": "#f59e0b"}),
                    html.Span(f"en {len(table_rows)} categorías distintas.", style={"color": "#64748b"}),
                ], style={"fontSize": "13px"})
            ])
            
        return info_html, table_rows


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
