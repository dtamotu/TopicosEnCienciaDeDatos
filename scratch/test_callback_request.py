import urllib.request
import json

payload = {
    "output": "active_filters_indicator.children..kpi_pings.children..kpi_users.children..kpi_cells.children..kpi_rg.children..cross_daily_line.figure..cross_spatial_heatmap.figure..cross_segment_bar.figure..cross_timeslot_bar.figure..cross_response_type_bar.figure..cross_poi_categories_bar.figure",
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
        {"id": "current_filters", "property": "data", "value": {"day": None, "segment": None, "response_type": None}},
        {"id": "dataset", "property": "value", "value": "Dataset 1 - Usual"},
        {"id": "exclude27", "property": "value", "value": ["exclude27"]}
    ]
}

url = "http://127.0.0.1:8050/_dash-update-component"
req = urllib.request.Request(
    url, 
    data=json.dumps(payload).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)

try:
    response = urllib.request.urlopen(req)
    print(f"Status: {response.status}")
    res_data = json.loads(response.read().decode('utf-8'))
    print("Keys in response:", list(res_data.keys()))
    print("Response output contains values for:")
    for out_id in res_data.get("response", {}).keys():
        print(f"  - {out_id}")
except Exception as e:
    print(f"Error calling _dash-update-component: {e}")
