from dash import dash_table, dcc, html


def create_layout(labels, exclude_day_27_default=False):
    # CSS Custom Properties are simulated via python style dictionaries.
    # We will use a premium color palette:
    # Primary: #4f46e5 (Indigo)
    # Secondary: #10b981 (Emerald)
    # Background: #f8fafc (Slate 50)
    # Card Background: #ffffff (White)
    # Text: #0f172a (Slate 900)
    
    return html.Div(
        style={
            "fontFamily": "'Outfit', 'Inter', system-ui, sans-serif",
            "backgroundColor": "#f8fafc",
            "padding": "24px",
            "minHeight": "100vh",
            "color": "#0f172a"
        },
        children=[
            dcc.Store(id="current_filters", data={"day": None, "segment": None, "response_type": None}),
            
            # --- HEADER ---
            html.Div(
                style={
                    "background": "linear-gradient(135deg, #1e1b4b 0%, #311042 100%)",
                    "padding": "32px",
                    "borderRadius": "16px",
                    "boxShadow": "0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1)",
                    "marginBottom": "24px",
                    "color": "white"
                },
                children=[
                    html.H1(
                        "Plataforma Analítica YJMob100K", 
                        style={"margin": "0 0 8px 0", "fontSize": "32px", "fontWeight": "800", "letterSpacing": "-0.025em"}
                    ),
                    html.P(
                        "Análisis avanzado de movilidad humana y patrones espaciotemporales a gran escala", 
                        style={"margin": "0", "fontSize": "16px", "color": "#cbd5e1", "fontWeight": "400"}
                    )
                ]
            ),
            
            # --- CONTROL PANEL ---
            html.Div(
                style={
                    "backgroundColor": "white",
                    "padding": "20px 24px",
                    "borderRadius": "12px",
                    "boxShadow": "0 1px 3px 0 rgba(0, 0, 0, 0.1), 0 1px 2px -1px rgba(0, 0, 0, 0.1)",
                    "marginBottom": "24px",
                    "display": "flex",
                    "flexWrap": "wrap",
                    "alignItems": "center",
                    "justifyContent": "space-between",
                    "gap": "16px"
                },
                children=[
                    html.Div([
                        html.Label(
                            "Conjunto de Datos Seleccionado:", 
                            style={"fontWeight": "600", "fontSize": "14px", "color": "#475569", "marginBottom": "6px", "display": "block"}
                        ),
                        dcc.Dropdown(
                            options=[{"label": lbl, "value": lbl} for lbl in labels],
                            value=labels[0],
                            id="dataset",
                            clearable=False,
                            style={"width": "380px", "borderRadius": "6px"}
                        ),
                    ]),
                    html.Div([
                        dcc.Checklist(
                            options=[{"label": " Excluir anomalías del día 27", "value": "exclude27"}],
                            value=["exclude27"] if exclude_day_27_default else [],
                            id="exclude27",
                            style={"fontWeight": "500", "color": "#475569", "fontSize": "14px"}
                        )
                    ], style={"paddingTop": "20px"})
                ]
            ),
            
            # --- TABS ---
            dcc.Tabs(
                id="main-tabs",
                value="tab-central",
                style={"height": "44px"},
                parent_style={"marginBottom": "24px"},
                children=[
                    # TAB 1: ANALISIS GENERAL INTERACTIVO Y DIAGNOSTICO
                    dcc.Tab(
                        label="📊 Análisis General Interactivo",
                        value="tab-central",
                        style={
                            "borderBottom": "2px solid #e2e8f0",
                            "padding": "12px 24px",
                            "fontWeight": "600",
                            "backgroundColor": "transparent",
                            "fontSize": "15px",
                            "color": "#64748b"
                        },
                        selected_style={
                            "borderTop": "none",
                            "borderBottom": "3px solid #4f46e5",
                            "padding": "12px 24px",
                            "fontWeight": "700",
                            "color": "#4f46e5",
                            "backgroundColor": "white",
                            "fontSize": "15px",
                            "borderRadius": "8px 8px 0 0"
                        },
                        children=[
                            html.Br(),
                            html.Div(
                                style={"backgroundColor": "#f8fafc", "padding": "0px", "borderRadius": "12px"},
                                children=[
                                    html.P(
                                        "Este panel integra todas las dimensiones analíticas con filtrado cruzado dinámico (Cross-Filtering). Haz clic en los segmentos de barras, en los puntos de la línea de tiempo, o en el mapa para propagar filtros e inspeccionar los datos.", 
                                        style={"fontStyle": "normal", "color": "#64748b", "fontSize": "14px", "marginBottom": "20px", "lineHeight": "1.5"}
                                    ),
                                    
                                    # Active filter indicator & reset button
                                    html.Div(
                                        style={
                                            "display": "flex",
                                            "alignItems": "center",
                                            "justifyContent": "space-between",
                                            "marginBottom": "24px",
                                            "backgroundColor": "#f1f5f9",
                                            "padding": "16px 24px",
                                            "borderRadius": "10px",
                                            "border": "1px solid #e2e8f0"
                                        },
                                        children=[
                                            html.Div(
                                                id="active_filters_indicator", 
                                                style={"fontSize": "15px", "fontWeight": "600", "color": "#1e293b"}
                                            ),
                                            html.Button(
                                                "Restablecer Filtros", 
                                                id="reset_filters_btn", 
                                                n_clicks=0, 
                                                style={
                                                    "backgroundColor": "#ef4444",
                                                    "color": "white",
                                                    "border": "none",
                                                    "padding": "8px 16px",
                                                    "borderRadius": "6px",
                                                    "cursor": "pointer",
                                                    "fontWeight": "600",
                                                    "fontSize": "13px",
                                                    "transition": "all 0.2s"
                                                }
                                            )
                                        ]
                                    ),
                                    
                                    # KPI Cards Row
                                    html.Div(
                                        style={"display": "flex", "justifyContent": "space-between", "gap": "16px", "marginBottom": "24px"},
                                        children=[
                                            html.Div([
                                                html.H5("Total de Conexiones (Pings)", style={"margin": "0 0 6px 0", "color": "#64748b", "fontSize": "12px", "fontWeight": "600", "textTransform": "uppercase"}),
                                                html.Div(id="kpi_pings", style={"fontSize": "24px", "fontWeight": "800", "color": "#1e293b"})
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "10px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)", "borderLeft": "4px solid #3b82f6"}),
                                            
                                            html.Div([
                                                html.H5("Usuarios Únicos Analizados", style={"margin": "0 0 6px 0", "color": "#64748b", "fontSize": "12px", "fontWeight": "600", "textTransform": "uppercase"}),
                                                html.Div(id="kpi_users", style={"fontSize": "24px", "fontWeight": "800", "color": "#1e293b"})
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "10px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)", "borderLeft": "4px solid #10b981"}),
                                            
                                            html.Div([
                                                html.H5("Promedio de Celdas Únicas por Usuario", style={"margin": "0 0 6px 0", "color": "#64748b", "fontSize": "12px", "fontWeight": "600", "textTransform": "uppercase"}),
                                                html.Div(id="kpi_cells", style={"fontSize": "24px", "fontWeight": "800", "color": "#1e293b"})
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "10px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)", "borderLeft": "4px solid #f59e0b"}),
                                            
                                            html.Div([
                                                html.H5("Radio de Giro Promedio del Usuario", style={"margin": "0 0 6px 0", "color": "#64748b", "fontSize": "12px", "fontWeight": "600", "textTransform": "uppercase"}),
                                                html.Div(id="kpi_rg", style={"fontSize": "24px", "fontWeight": "800", "color": "#1e293b"})
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "10px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)", "borderLeft": "4px solid #f97316"})
                                        ]
                                    ),
                                    
                                    # Rows of Graphs
                                    html.Div(
                                        style={"display": "flex", "flexDirection": "column", "gap": "24px"},
                                        children=[
                                            # Row 1: Map and Clicked Cell POIs side-by-side
                                            html.Div(
                                                style={"display": "flex", "gap": "24px"},
                                                children=[
                                                    # Map Column
                                                    html.Div([
                                                        html.H4("🗺️ Densidad y Concentración Espacial de la Movilidad", style={"marginTop": "0", "fontSize": "18px", "fontWeight": "700", "color": "#1e293b"}),
                                                        html.P("Intensidad de uso del espacio expresada en log(1+pings). Haz clic en una celda para ver sus Puntos de Interés (POI).", style={"fontSize": "12px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                        dcc.Graph(id="cross_spatial_heatmap", style={"height": "550px"})
                                                    ], style={"flex": "2.2", "backgroundColor": "white", "padding": "24px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"}),
                                                    
                                                    # Selected Cell POIs Column
                                                    html.Div([
                                                        html.H4("📍 Puntos de Interés (POI) de la Celda Seleccionada", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                        html.P("Categorías y cantidades de POIs en la celda cliqueada en el mapa.", style={"fontSize": "11px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                        html.Div(id="clicked_cell_poi_info", style={"marginBottom": "15px"}),
                                                        dash_table.DataTable(
                                                            id="clicked_cell_poi_table",
                                                            columns=[
                                                                {"name": "Categoría de POI", "id": "category"},
                                                                {"name": "Cantidad", "id": "count"},
                                                                {"name": "Porcentaje", "id": "percentage"}
                                                            ],
                                                            data=[],
                                                            page_size=7,
                                                            style_cell={"textAlign": "left", "padding": "8px", "fontFamily": "inherit", "fontSize": "13px"},
                                                            style_header={"fontWeight": "bold", "backgroundColor": "#f8fafc", "color": "#1e293b", "borderBottom": "2px solid #cbd5e1"},
                                                            style_data={"borderBottom": "1px solid #f1f5f9"},
                                                            sort_action="native"
                                                        )
                                                    ], style={"flex": "1", "backgroundColor": "white", "padding": "24px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)", "display": "flex", "flexDirection": "column"})
                                                ]
                                            ),
                                            
                                            # Row 2: Temporal Evolution Charts
                                            html.Div(
                                                style={"display": "flex", "gap": "24px"},
                                                children=[
                                                    html.Div([
                                                        html.H4("📈 Evolución Diaria de Conexiones y Actividad de Usuarios", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                        html.P("Haz clic en cualquier punto diario para filtrar los datos.", style={"fontSize": "11px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                        dcc.Graph(id="cross_daily_line")
                                                    ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"}),
                                                    
                                                    html.Div([
                                                        html.H4("🕒 Patrón Horario de Conexiones (Intervalos de 30 min)", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                        html.P("Perfil horario promedio de la población filtrada.", style={"fontSize": "11px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                        dcc.Graph(id="cross_timeslot_bar")
                                                    ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"})
                                                ]
                                            ),
                                            
                                            # Row 3: User Profiling Charts
                                            html.Div(
                                                style={"display": "flex", "gap": "24px"},
                                                children=[
                                                    html.Div([
                                                        html.H4("👥 Perfiles y Arquetipos de Movilidad Humana", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                        html.P("Haz clic en un arquetipo para filtrar la población completa.", style={"fontSize": "11px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                        dcc.Graph(id="cross_segment_bar")
                                                    ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"}),
                                                    
                                                    html.Div([
                                                        html.H4("⚠️ Impacto de la Emergencia en la Dispersión Individual (RG)", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                        html.P("Haz clic en una barra para filtrar por tipo de respuesta.", style={"fontSize": "11px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                        dcc.Graph(id="cross_response_type_bar")
                                                    ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"})
                                                ]
                                            ),
                                            
                                            # Row 4: POI Global Affinities Chart
                                            html.Div([
                                                html.H4("🏢 Afinidades y Preferencias por Categorías de Puntos de Interés (POI) - Global", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                html.P("Atracción e influencia espacial ponderada por visitas de usuarios.", style={"fontSize": "11px", "color": "#94a3b8", "marginTop": "-8px", "marginBottom": "12px"}),
                                                dcc.Graph(id="cross_poi_categories_bar")
                                            ], style={"width": "100%", "backgroundColor": "white", "padding": "24px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"}),
                                            
                                            html.Br(),
                                            # Collapsible Data Quality and Hypothesis section
                                            html.Details(
                                                style={
                                                    "backgroundColor": "white",
                                                    "borderRadius": "12px",
                                                    "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)",
                                                    "border": "1px solid #e2e8f0",
                                                    "padding": "20px",
                                                    "marginTop": "12px"
                                                },
                                                children=[
                                                    html.Summary(
                                                        "🔍 Ver Calidad de Datos, Diagnósticos e Hipótesis Científicas",
                                                        style={
                                                            "fontSize": "16px",
                                                            "fontWeight": "700",
                                                            "color": "#4f46e5",
                                                            "cursor": "pointer",
                                                            "outline": "none",
                                                            "userSelect": "none"
                                                        }
                                                    ),
                                                    html.Div(
                                                        style={"display": "flex", "flexDirection": "column", "gap": "24px", "marginTop": "20px"},
                                                        children=[
                                                            # Fila 1: Resumen y Anomalías
                                                            html.Div(
                                                                style={"display": "flex", "gap": "24px", "flexWrap": "wrap"},
                                                                children=[
                                                                    html.Div([
                                                                        html.H4("📋 Ficha Técnica e Integridad de los Datos", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                                        html.P("Resumen general de filas, conteos, valores nulos y control de rangos.", style={"fontSize": "12px", "color": "#64748b", "marginTop": "-8px"}),
                                                                        dash_table.DataTable(
                                                                            id="summary_table",
                                                                            page_size=20,
                                                                            style_cell={"textAlign": "left", "padding": "8px", "fontFamily": "inherit", "fontSize": "13px"},
                                                                            style_header={"fontWeight": "bold", "backgroundColor": "#f8fafc", "color": "#1e293b", "borderBottom": "2px solid #cbd5e1"},
                                                                            style_data={"borderBottom": "1px solid #f1f5f9"}
                                                                        )
                                                                    ], style={"flex": "1.2", "minWidth": "300px", "backgroundColor": "#f8fafc", "padding": "20px", "borderRadius": "8px", "border": "1px solid #e2e8f0"}),
                                                                    
                                                                    html.Div([
                                                                        html.H4("🚨 Análisis y Diagnóstico de Anomalías (Caso Día 27)", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                                        html.Div(
                                                                            id="day27_text", 
                                                                            style={"fontWeight": "600", "fontSize": "14px", "color": "#ef4444", "backgroundColor": "#fef2f2", "padding": "16px", "borderRadius": "8px", "borderLeft": "4px solid #ef4444", "lineHeight": "1.5", "marginBottom": "20px"}
                                                                        ),
                                                                        
                                                                        html.H4("📐 Coeficiente de Gini para Concentración Espacial", style={"marginTop": "10px", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                                        html.P("Gini = 0 indica dispersión espacial homogénea; Gini = 1 indica concentración extrema en pocas celdas.", style={"fontSize": "12px", "color": "#64748b", "marginTop": "-8px"}),
                                                                        dash_table.DataTable(
                                                                            id="gini_table",
                                                                            page_size=10,
                                                                            style_cell={"textAlign": "left", "padding": "8px", "fontFamily": "inherit", "fontSize": "13px"},
                                                                            style_header={"fontWeight": "bold", "backgroundColor": "#f8fafc", "color": "#1e293b", "borderBottom": "2px solid #cbd5e1"},
                                                                            style_data={"borderBottom": "1px solid #f1f5f9"}
                                                                        )
                                                                    ], style={"flex": "1", "minWidth": "300px", "backgroundColor": "#f8fafc", "padding": "20px", "borderRadius": "8px", "border": "1px solid #e2e8f0", "display": "flex", "flexDirection": "column"})
                                                                ]
                                                            ),
                                                            
                                                            # Fila 2: Hipótesis Científicas
                                                            html.Div([
                                                                html.H4("💡 Validación y Contraste de Hipótesis Científicas", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700", "color": "#1e293b"}),
                                                                html.P("Descripción científica de las hipótesis formuladas, cómo contrastarlas en la plataforma y el criterio metodológico adoptado.", style={"fontSize": "12px", "color": "#64748b", "marginTop": "-8px"}),
                                                                dash_table.DataTable(
                                                                    id="hypothesis_table",
                                                                    page_size=10,
                                                                    style_cell={
                                                                        "textAlign": "left", 
                                                                        "whiteSpace": "normal", 
                                                                        "height": "auto", 
                                                                        "padding": "10px",
                                                                        "fontFamily": "inherit",
                                                                        "fontSize": "13px"
                                                                    },
                                                                    style_header={"fontWeight": "bold", "backgroundColor": "#f8fafc", "color": "#1e293b", "borderBottom": "2px solid #cbd5e1"},
                                                                    style_data={"borderBottom": "1px solid #f1f5f9"}
                                                                )
                                                            ], style={"backgroundColor": "#f8fafc", "padding": "20px", "borderRadius": "8px", "border": "1px solid #e2e8f0"})
                                                        ]
                                                    )
                                                ]
                                            )
                                        ]
                                    )
                                ]
                            )
                        ]
                    ),
                    
                    # TAB 2: EVOLUCION SEMANAL
                    dcc.Tab(
                        label="📅 Análisis de Evolución Semanal",
                        value="tab-semanal",
                        style={
                            "borderBottom": "2px solid #e2e8f0",
                            "padding": "12px 24px",
                            "fontWeight": "600",
                            "backgroundColor": "transparent",
                            "fontSize": "15px",
                            "color": "#64748b"
                        },
                        selected_style={
                            "borderTop": "none",
                            "borderBottom": "3px solid #4f46e5",
                            "padding": "12px 24px",
                            "fontWeight": "700",
                            "color": "#4f46e5",
                            "backgroundColor": "white",
                            "fontSize": "15px",
                            "borderRadius": "8px 8px 0 0"
                        },
                        children=[
                            html.Br(),
                            html.P(
                                "Análisis de comportamiento e indicadores de movilidad segmentados por semana natural. Permite seguir tendencias de mediano plazo e identificar rupturas estructurales en la movilidad.",
                                style={"color": "#64748b", "fontSize": "14px", "marginBottom": "20px"}
                            ),
                            html.Div(
                                style={"display": "flex", "flexDirection": "column", "gap": "24px"},
                                children=[
                                    html.Div(
                                        style={"display": "flex", "gap": "24px"},
                                        children=[
                                            html.Div([
                                                html.H4("📈 Evolución Semanal de Conexiones y Participación de Usuarios", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700"}),
                                                dcc.Graph(id="weekly_activity_line")
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"}),
                                            
                                            html.Div([
                                                html.H4("📉 Tendencia de Dispersión y Cobertura Espacial Semanal", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700"}),
                                                dcc.Graph(id="weekly_mobility_line")
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"})
                                        ]
                                    ),
                                    
                                    html.Div(
                                        style={"display": "flex", "gap": "24px"},
                                        children=[
                                            html.Div([
                                                html.H4("🗺️ Distribución Espacial de Conexiones por Semana", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700"}),
                                                html.Div([
                                                    html.Label("Seleccionar Semana:", style={"fontWeight": "600", "fontSize": "13px", "color": "#475569", "marginBottom": "6px", "display": "block"}),
                                                    dcc.Dropdown(
                                                        id="weekly_map_selector",
                                                        options=[{"label": f"Semana {w}", "value": w} for w in range(1, 12)],
                                                        value=1,
                                                        clearable=False,
                                                        style={"width": "180px", "borderRadius": "6px", "marginBottom": "12px"}
                                                    )
                                                ]),
                                                dcc.Graph(id="weekly_spatial_heatmap")
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"}),
                                            
                                            html.Div([
                                                html.H4("📊 Comparativa de Movilidad: Periodo Regular (Usual) vs Emergencia", style={"marginTop": "0", "fontSize": "16px", "fontWeight": "700"}),
                                                dcc.Graph(id="weekly_bau_vs_emerg_bar")
                                            ], style={"flex": "1", "backgroundColor": "white", "padding": "20px", "borderRadius": "12px", "boxShadow": "0 1px 3px 0 rgba(0,0,0,0.05)"})
                                        ]
                                    )
                                ]
                            )
                        ]
                    )
                ]
            )
        ]
    )
