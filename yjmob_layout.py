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
                ])
            ])
        ]
    )
