from dash import dash_table, dcc, html


def create_layout(labels, exclude_day_27_default=False):
    return html.Div(
        style={"fontFamily": "Arial", "padding": "18px"},
        children=[
            html.H1("Dashboard exploratorio YJMob100K"),
            html.Div([
                html.Label("Dataset"),
                dcc.Dropdown(labels, labels[0], id="dataset", clearable=False, style={"width": "420px"}),
                dcc.Checklist(
                    options=[{"label": "Excluir día 27 en gráficos temporales", "value": "exclude27"}],
                    value=["exclude27"] if exclude_day_27_default else [],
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
                ]),
                dcc.Tab(label="8. Iteración 1 – Perfiles", children=[
                    html.Br(),
                    html.P(
                        "Algoritmos 1-3: segmentación de arquetipos de movilidad, "
                        "entropía de ubicación (Shannon) y perfil temporal de actividad.",
                        style={"fontStyle": "italic"}
                    ),
                    html.H4("Segmentación de movilidad (4 arquetipos)"),
                    dcc.Graph(id="segment_scatter"),
                    dcc.Graph(id="segment_bar"),
                    html.H4("Entropía de ubicación por usuario"),
                    html.Div(
                        id="entropy_status",
                        style={"color": "#888", "marginBottom": "6px"}
                    ),
                    dcc.Graph(id="entropy_hist"),
                    html.H4("Perfil temporal de actividad"),
                    dcc.Graph(id="temporal_type_bar"),
                    dcc.Graph(id="peak_hour_hist"),
                ]),
                dcc.Tab(label="9. Iteración 2 – Emergencia Δ y POI", children=[
                    html.Br(),
                    html.P(
                        "Algoritmos 4-6: delta de radio de giro (BAU vs emergencia), "
                        "afinidad POI ponderada por pings y concentración espacial (Gini).",
                        style={"fontStyle": "italic"}
                    ),
                    html.H4("Cambio de movilidad durante la emergencia (Dataset 2)"),
                    dcc.Graph(id="delta_rg_hist"),
                    dcc.Graph(id="response_type_bar"),
                    dcc.Graph(id="rg_bau_vs_emg"),
                    html.H4("Afinidad de actividad por tema POI"),
                    dcc.Graph(id="poi_affinity_bar"),
                    html.H4("Concentración espacial — coeficiente de Gini"),
                    dash_table.DataTable(
                        id="gini_table",
                        page_size=10,
                        style_cell={"textAlign": "left", "padding": "6px"},
                        style_header={"fontWeight": "bold"}
                    ),
                ]),
                dcc.Tab(label="10. Análisis Semanal", children=[
                    html.Br(),
                    html.P(
                        "Análisis de evolución temporal a nivel de semanas (semana = día // 7 + 1). "
                        "Permite contrastar los cambios de comportamiento a mediano plazo.",
                        style={"fontStyle": "italic"}
                    ),
                    html.H4("Actividad Semanal: Pings y Usuarios Activos"),
                    dcc.Graph(id="weekly_activity_line"),
                    html.H4("Métricas de Movilidad Promedio Semanal"),
                    dcc.Graph(id="weekly_mobility_line"),
                    html.H4("Mapa de Calor Espacial Semanal Interactiva"),
                    html.Div([
                        html.Label("Selecciona la semana:"),
                        dcc.Dropdown(
                            id="weekly_map_selector",
                            options=[{"label": f"Semana {w}", "value": w} for w in range(1, 12)],
                            value=1,
                            clearable=False,
                            style={"width": "200px", "marginBottom": "15px"}
                        )
                    ]),
                    dcc.Graph(id="weekly_spatial_heatmap"),
                    html.H4("Comparación de Movilidad BAU vs Emergencia (Dataset 2)"),
                    dcc.Graph(id="weekly_bau_vs_emerg_bar")
                ]),
            ])
        ]
    )
