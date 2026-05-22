from dash import dash_table, dcc, html


def create_layout(labels, exclude_day_27_default=False):
    return html.Div(
        style={"fontFamily": "Arial", "padding": "18px"},
        children=[
            dcc.Store(id="current_filters", data={"day": None, "segment": None, "response_type": None}),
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
                dcc.Tab(label="🚀 Dashboard Centralizado", children=[
                    html.Br(),
                    html.Div([
                        html.P("Este panel integra todos los análisis y permite interactuar entre ellos (Cross-Filtering). Haz clic en los gráficos para aplicar filtros y observa cómo se actualiza el resto de las visualizaciones.", style={"fontStyle": "italic", "color": "#555"}),
                        
                        html.Div([
                            html.Div(id="active_filters_indicator", style={"display": "inline-block", "fontSize": "16px", "fontWeight": "bold", "color": "#2c3e50"}),
                            html.Button("Restablecer Filtros", id="reset_filters_btn", n_clicks=0, style={"backgroundColor": "#e74c3c", "color": "white", "border": "none", "padding": "8px 16px", "borderRadius": "4px", "cursor": "pointer", "fontWeight": "bold", "marginLeft": "20px"})
                        ], style={"display": "flex", "alignItems": "center", "marginBottom": "20px", "backgroundColor": "#ecf0f1", "padding": "15px", "borderRadius": "8px"}),
                        
                        html.Div([
                            html.Div([
                                html.H5("Registros Totales (Pings)", style={"margin": "0 0 5px 0", "color": "#7f8c8d", "fontSize": "13px"}),
                                html.Div(id="kpi_pings", style={"fontSize": "22px", "fontWeight": "bold", "color": "#2c3e50"})
                            ], style={"flex": "1", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.1)", "margin": "0 10px", "textAlign": "center", "borderLeft": "5px solid #3498db"}),
                            
                            html.Div([
                                html.H5("Usuarios Activos", style={"margin": "0 0 5px 0", "color": "#7f8c8d", "fontSize": "13px"}),
                                html.Div(id="kpi_users", style={"fontSize": "22px", "fontWeight": "bold", "color": "#2c3e50"})
                            ], style={"flex": "1", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.1)", "margin": "0 10px", "textAlign": "center", "borderLeft": "5px solid #2ecc71"}),
                            
                            html.Div([
                                html.H5("Celdas Únicas Promedio", style={"margin": "0 0 5px 0", "color": "#7f8c8d", "fontSize": "13px"}),
                                html.Div(id="kpi_cells", style={"fontSize": "22px", "fontWeight": "bold", "color": "#2c3e50"})
                            ], style={"flex": "1", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.1)", "margin": "0 10px", "textAlign": "center", "borderLeft": "5px solid #f1c40f"}),
                            
                            html.Div([
                                html.H5("Radio de Giro Promedio", style={"margin": "0 0 5px 0", "color": "#7f8c8d", "fontSize": "13px"}),
                                html.Div(id="kpi_rg", style={"fontSize": "22px", "fontWeight": "bold", "color": "#2c3e50"})
                            ], style={"flex": "1", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.1)", "margin": "0 10px", "textAlign": "center", "borderLeft": "5px solid #e67e22"})
                        ], style={"display": "flex", "justifyContent": "space-between", "margin": "0 -10px 25px -10px"}),
                        
                        html.Div([
                            html.Div([
                                html.H4("Evolución Temporal (Pings y Usuarios por Día)", style={"marginTop": "0"}),
                                html.P("Haz clic en un punto/día para filtrar por ese día en específico.", style={"fontSize": "12px", "color": "#7f8c8d", "margin": "-10px 0 10px 0"}),
                                dcc.Graph(id="cross_daily_line")
                            ], style={"width": "49%", "display": "inline-block", "verticalAlign": "top", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.05)", "marginRight": "2%"}),
                            
                            html.Div([
                                html.H4("Distribución Espacial (Visitas por Celda)", style={"marginTop": "0"}),
                                html.P("Mapa de calor log(1+pings). Se actualiza con el día, segmento o tipo de respuesta.", style={"fontSize": "12px", "color": "#7f8c8d", "margin": "-10px 0 10px 0"}),
                                dcc.Graph(id="cross_spatial_heatmap")
                            ], style={"width": "49%", "display": "inline-block", "verticalAlign": "top", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.05)"})
                        ], style={"marginBottom": "25px", "display": "flex", "justifyContent": "space-between"}),
                        
                        html.Div([
                            html.Div([
                                html.H4("Arquetipos de Movilidad (Segmentación)", style={"marginTop": "0"}),
                                html.P("Haz clic en una barra para filtrar los datos por arquetipo.", style={"fontSize": "12px", "color": "#7f8c8d", "margin": "-10px 0 10px 0"}),
                                dcc.Graph(id="cross_segment_bar")
                            ], style={"width": "49%", "display": "inline-block", "verticalAlign": "top", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.05)", "marginRight": "2%"}),
                            
                            html.Div([
                                html.H4("Distribución Temporal por Timeslot (Bloques de 30 mins)", style={"marginTop": "0"}),
                                html.P("Actividad promedio en el día, filtrada según tu selección.", style={"fontSize": "12px", "color": "#7f8c8d", "margin": "-10px 0 10px 0"}),
                                dcc.Graph(id="cross_timeslot_bar")
                            ], style={"width": "49%", "display": "inline-block", "verticalAlign": "top", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.05)"})
                        ], style={"marginBottom": "25px", "display": "flex", "justifyContent": "space-between"}),
                        
                        html.Div([
                            html.Div([
                                html.H4("Respuesta a Emergencias (BAU vs Emergencia)", style={"marginTop": "0"}),
                                html.P("Haz clic en una barra para filtrar por tipo de respuesta. Solo disponible en Dataset 2.", style={"fontSize": "12px", "color": "#7f8c8d", "margin": "-10px 0 10px 0"}),
                                dcc.Graph(id="cross_response_type_bar")
                            ], style={"width": "49%", "display": "inline-block", "verticalAlign": "top", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.05)", "marginRight": "2%"}),
                            
                            html.Div([
                                html.H4("Afinidad de Actividad por Categorías POI", style={"marginTop": "0"}),
                                html.P("Afinidad ponderada por pings. Refleja qué tipos de lugares concentran más visitas.", style={"fontSize": "12px", "color": "#7f8c8d", "margin": "-10px 0 10px 0"}),
                                dcc.Graph(id="cross_poi_categories_bar")
                            ], style={"width": "49%", "display": "inline-block", "verticalAlign": "top", "backgroundColor": "white", "padding": "15px", "borderRadius": "8px", "boxShadow": "0 2px 4px rgba(0,0,0,0.05)"})
                        ], style={"display": "flex", "justifyContent": "space-between"})
                    ], style={"backgroundColor": "#f8f9fa", "padding": "20px", "borderRadius": "12px"})
                ]),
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
