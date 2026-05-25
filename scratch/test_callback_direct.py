import sys
import os
import json

sys.path.insert(0, r"c:\Users\David\Documents\2026\CD\yjmob")

from app_yjmob_dashboard import create_app

app = create_app()
client = app.server.test_client()

callback_key = "..active_filters_indicator.children...kpi_pings.children...kpi_users.children...kpi_cells.children...kpi_rg.children...cross_daily_line.figure...cross_spatial_heatmap.figure...cross_segment_bar.figure...cross_timeslot_bar.figure...cross_response_type_bar.figure...cross_poi_categories_bar.figure.."

scenarios = [
    {"name": "1. Vista Global (Sin Filtros)", "filters": {"day": None, "segment": None, "response_type": None}, "dataset": "Dataset 1 - Usual"},
    {"name": "2. Filtro de Día (Día 10)", "filters": {"day": 10, "segment": None, "response_type": None}, "dataset": "Dataset 1 - Usual"},
    {"name": "3. Filtro de Arquetipo (Nomade)", "filters": {"day": None, "segment": "Nomade", "response_type": None}, "dataset": "Dataset 1 - Usual"},
    {"name": "4. Filtro de Respuesta (Contractor en Dataset 2)", "filters": {"day": None, "segment": None, "response_type": "Contractor"}, "dataset": "Dataset 2 - Usual + emergencia"},
]

for sc in scenarios:
    print(f"\n--- Probando escenario: {sc['name']} ---")
    payload = {
        "output": callback_key,
        "outputs": [
            {"id": "active_filters_indicator", "property": "children"},
            {"id": "kpi_pings", "property": "children"},
            {"id": "kpi_users", "property": "children"},
            {"id": "kpi_cells", "property": "children"},
            {"id": "kpi_rg", "property": "children"},
            {"id": "cross_daily_line", "property": "figure"},
            {"id": "cross_spatial_heatmap", "property": "figure"},
            {"id": "cross_segment_bar", "property": "figure"},
            {"id": "cross_timeslot_bar", "property": "figure"},
            {"id": "cross_response_type_bar", "property": "figure"},
            {"id": "cross_poi_categories_bar", "property": "figure"}
        ],
        "inputs": [
            {"id": "current_filters", "property": "data", "value": sc["filters"]},
            {"id": "dataset", "property": "value", "value": sc["dataset"]},
            {"id": "exclude27", "property": "value", "value": ["exclude27"]}
        ]
    }
    
    response = client.post(
        "/_dash-update-component",
        data=json.dumps(payload),
        content_type="application/json"
    )
    
    print("Status code:", response.status_code)
    if response.status_code != 200:
        print("FAILED!")
        print(response.data.decode('utf-8'))
        sys.exit(1)
    else:
        res_data = json.loads(response.data.decode('utf-8'))
        indicator = res_data["response"]["active_filters_indicator"]["children"]
        print(f"SUCCESS! Indicator text: '{indicator}'")
        
print("\nAll filtering scenarios verified successfully!")
