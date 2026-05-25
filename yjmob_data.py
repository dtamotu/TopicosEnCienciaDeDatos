import json
import os
from collections import Counter, defaultdict

import numpy as np
import pandas as pd


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, "cache_yjmob")
os.makedirs(CACHE_DIR, exist_ok=True)

DATASETS = {
    "Dataset 1 - Usual": "yjmob100k-dataset1.csv",
    "Dataset 2 - Usual + emergencia": "yjmob100k-dataset2.csv"
}

CHUNKSIZE = 1_000_000
MAX_ROWS = None
EXCLUDE_DAY_27_DEFAULT = False
CELL_SIZE_KM = 0.5

# Tipos óptimos: solo positivos, mínima memoria
DTYPES = {
    "user_id": "uint32",  # hasta 4,294,967,295
    "day": "uint8",      # hasta 255
    "timeslot": "uint8", # hasta 255
    "x": "uint8",        # hasta 255
    "y": "uint8",        # hasta 255
}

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
        # Mapear dtypes a los nombres reales del CSV (pueden ser "uid", "user id", etc.)
        col_real_to_logical = {v: k for k, v in colmap.items()}
        dtype_csv = {v: DTYPES[k] for k, v in colmap.items()}

        reader = pd.read_csv(
            path,
            usecols=list(colmap.values()),
            dtype=dtype_csv,
            chunksize=CHUNKSIZE
        )
        for part in reader:
            part = part.rename(columns=col_real_to_logical)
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
            dtype=DTYPES,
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
    # Solo selecciona y copia columnas; los tipos ya vienen correctos del read_csv
    return df[["user_id", "day", "timeslot", "x", "y"]].copy()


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
    tag_name = tag(label)
    summary_path = os.path.join(CACHE_DIR, f"{tag_name}_summary.json")
    required = [
        summary_path,
        os.path.join(CACHE_DIR, f"{tag_name}_daily.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_timeslot.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_day_timeslot.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_cell_counts.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_user_counts.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_user_cells.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_home_ratio.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_rg.csv"),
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
    daily_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_daily.csv"), index=False)

    timeslot_df = counter_to_df(timeslot, ["timeslot", "pings"]).sort_values("timeslot")
    timeslot_df["hora"] = timeslot_df["timeslot"].apply(lambda t: f"{int(t)//2:02d}:{'30' if int(t)%2 else '00'}") if len(timeslot_df) else []
    timeslot_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_timeslot.csv"), index=False)

    counter_to_df(day_timeslot, ["day", "timeslot", "pings"]).sort_values(["day", "timeslot"]).to_csv(os.path.join(CACHE_DIR, f"{tag_name}_day_timeslot.csv"), index=False)

    cell_df = counter_to_df(cell_counts, ["cell", "pings"])
    if len(cell_df):
        cell_df["x"] = cell_df["cell"] // 1000
        cell_df["y"] = cell_df["cell"] % 1000
        cell_df = cell_df[["x", "y", "pings"]].sort_values("pings", ascending=False)
    cell_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_cell_counts.csv"), index=False)

    user_df = counter_to_df(user_counts, ["user_id", "pings"]).sort_values("pings", ascending=False)
    user_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_user_counts.csv"), index=False)

    user_cells = defaultdict(int)
    home_max = defaultdict(int)
    for (u, c), n in user_cell_counts.items():
        user_cells[u] += 1
        if n > home_max[u]:
            home_max[u] = n
    user_cells_df = pd.DataFrame({"user_id": list(user_cells.keys()), "unique_cells": list(user_cells.values())})
    user_cells_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_user_cells.csv"), index=False)

    home_rows = []
    for u, n in user_counts.items():
        home_rows.append({"user_id": u, "home_ratio": home_max.get(u, 0) / n if n else np.nan})
    pd.DataFrame(home_rows).to_csv(os.path.join(CACHE_DIR, f"{tag_name}_home_ratio.csv"), index=False)

    rg_rows = []
    for (period, u), values in period_stats.items():
        n, sx, sy, sr2 = values
        if n > 0:
            mx = sx / n
            my = sy / n
            rg = np.sqrt(max((sr2 / n) - (mx * mx + my * my), 0.0)) * CELL_SIZE_KM
            rg_rows.append({"period": period, "user_id": u, "rg_km": rg, "pings": n})
    pd.DataFrame(rg_rows).to_csv(os.path.join(CACHE_DIR, f"{tag_name}_rg.csv"), index=False)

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
        df = pd.read_csv(path, header=None)
        # map 1-based index (row index + 1) to the category name in first column
        return {str(i + 1): str(row[0]) for i, row in df.iterrows()}
    except Exception:
        return {}


def prepare_poi_cache():
    poi_path = os.path.join(BASE_DIR, "cell_POIcat.csv")
    out_cells = os.path.join(CACHE_DIR, "poi_cells.csv")
    out_cats = os.path.join(CACHE_DIR, "poi_categories.csv")
    if not os.path.exists(poi_path):
        return
    
    # Force recalculation if they exist but were generated in incorrect format
    df = pd.read_csv(poi_path)
    cols_norm = {norm_col(c): c for c in df.columns}
    
    x_col = next((cols_norm[c] for c in ["x", "cell_x", "grid_x"] if c in cols_norm), df.columns[0])
    y_col = next((cols_norm[c] for c in ["y", "cell_y", "grid_y"] if c in cols_norm), df.columns[1])
    cat_col = next((cols_norm[c] for c in ["poi_category", "poicategory", "category"] if c in cols_norm), None)
    count_col = next((cols_norm[c] for c in ["poi_count", "poicount", "count"] if c in cols_norm), None)
    
    if not cat_col:
        cat_col = df.columns[2]
    if not count_col:
        count_col = df.columns[3]
        
    df = df.rename(columns={x_col: "x", y_col: "y", cat_col: "POIcategory", count_col: "POI_count"})
    df["x"] = pd.to_numeric(df["x"], errors="coerce")
    df["y"] = pd.to_numeric(df["y"], errors="coerce")
    df["POIcategory"] = pd.to_numeric(df["POIcategory"], errors="coerce")
    df["POI_count"] = pd.to_numeric(df["POI_count"], errors="coerce")
    df = df.dropna(subset=["x", "y", "POIcategory", "POI_count"])
    df["x"] = df["x"].astype(int)
    df["y"] = df["y"].astype(int)
    df["POIcategory"] = df["POIcategory"].astype(int)
    df["POI_count"] = df["POI_count"].astype(int)
    
    # Save cell total POI
    cells_df = df.groupby(["x", "y"])["POI_count"].sum().reset_index(name="total_poi")
    cells_df.to_csv(out_cells, index=False)
    
    # Save category counts
    cats_grouped = df.groupby("POIcategory")["POI_count"].sum().reset_index(name="total_poi")
    cat_map = load_poi_categories_map()
    cat_rows = []
    for row in cats_grouped.itertuples(index=False):
        cat_id = row.POIcategory
        total = float(row.total_poi)
        label = cat_map.get(str(cat_id), f"Categoría {cat_id}")
        cat_rows.append({"category": label, "raw_category": str(cat_id), "total_poi": total})
        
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


def prepare_weekly_cache(label, path):
    tag_name = tag(label)
    summary_path = os.path.join(CACHE_DIR, f"{tag_name}_weekly_summary.csv")
    spatial_path = os.path.join(CACHE_DIR, f"{tag_name}_weekly_spatial.csv")
    
    if os.path.exists(summary_path) and os.path.exists(spatial_path):
        return
        
    print(f"Generando caché semanal para {label}...")
    stats = defaultdict(lambda: [0, 0.0, 0.0, 0.0, set()])
    spatial = Counter()
    
    for df in chunks(path):
        valid = df.dropna(subset=["user_id", "day", "timeslot", "x", "y"]).copy()
        valid = valid[(valid["day"].between(0, 74)) & (valid["timeslot"].between(0, 47)) & (valid["x"].between(1, 200)) & (valid["y"].between(1, 200))]
        if len(valid) == 0:
            continue
            
        valid["week"] = valid["day"] // 7 + 1
        valid["cell"] = valid["x"].astype("int32") * 1000 + valid["y"].astype("int32")
        valid["r2"] = valid["x"].astype(float)**2 + valid["y"].astype(float)**2
        
        # Accumulate spatial
        for k, v in valid.groupby(["week", "x", "y"]).size().items():
            spatial[k] += int(v)
            
        # Group by and aggregate to a temporary df
        grouped = valid.groupby(["week", "user_id"])
        agg_chunk = grouped.agg(
            pings=("cell", "size"),
            sx=("x", "sum"),
            sy=("y", "sum"),
            sr2=("r2", "sum"),
            cells=("cell", lambda s: set(s))
        ).reset_index()
        
        # Now update our global dictionary
        for row in agg_chunk.itertuples(index=False):
            key = (int(row.week), int(row.user_id))
            curr = stats[key]
            curr[0] += int(row.pings)
            curr[1] += float(row.sx)
            curr[2] += float(row.sy)
            curr[3] += float(row.sr2)
            curr[4].update(row.cells)
            
    # Now let's build the weekly summary
    rows = []
    for (wk, uid), (pings, sx, sy, sr2, cells) in stats.items():
        mx = sx / pings
        my = sy / pings
        rg = np.sqrt(max((sr2 / pings) - (mx * mx + my * my), 0.0)) * CELL_SIZE_KM
        rows.append({
            "week": wk,
            "user_id": uid,
            "pings": pings,
            "unique_cells": len(cells),
            "rg_km": rg
        })
        
    user_week_df = pd.DataFrame(rows)
    weekly_summary = user_week_df.groupby("week").agg(
        pings=("pings", "sum"),
        active_users=("user_id", "nunique"),
        avg_pings_per_user=("pings", "mean"),
        avg_cells_per_user=("unique_cells", "mean"),
        avg_rg_km=("rg_km", "mean")
    ).reset_index()
    
    weekly_summary.to_csv(summary_path, index=False)
    
    # Save spatial
    spatial_rows = []
    for (wk, x, y), pings in spatial.items():
        spatial_rows.append({"week": wk, "x": x, "y": y, "pings": pings})
    pd.DataFrame(spatial_rows).sort_values(["week", "pings"], ascending=[True, False]).to_csv(spatial_path, index=False)
    print(f"Caché semanal para {label} generado con éxito.")


def prepare_crossfilter_cache(label, path):
    tag_name = tag(label)
    required = [
        os.path.join(CACHE_DIR, f"{tag_name}_day_cell_counts.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_segment_daily.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_segment_cell_counts.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_segment_timeslot.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_response_daily.csv"),
        os.path.join(CACHE_DIR, f"{tag_name}_response_cell_counts.csv"),
    ]
    if all(os.path.exists(p) for p in required):
        return

    print(f"Generando caché de cross-filtering para {label}...")
    seg_path = os.path.join(CACHE_DIR, f"{tag_name}_mobility_segments.csv")
    emg_path = os.path.join(CACHE_DIR, f"{tag_name}_emergency_delta.csv")

    if not os.path.exists(seg_path):
        print(f"  El archivo de segmentos {seg_path} no existe. Intentando generarlo...")
        from yjmob_analytics import compute_mobility_segments
        compute_mobility_segments(label)

    if not os.path.exists(seg_path):
        print(f"  No se pudo cargar o generar los segmentos para {label}.")
        return

    segs = pd.read_csv(seg_path)
    user_to_seg = segs.set_index("user_id")["segment"].to_dict()

    user_to_emg = {}
    if "Dataset 2" in label:
        if not os.path.exists(emg_path):
            from yjmob_analytics import compute_emergency_delta
            compute_emergency_delta(label)
        if os.path.exists(emg_path):
            emg = pd.read_csv(emg_path)
            user_to_emg = emg.set_index("user_id")["response_type"].to_dict()

    # Lists of dataframes for fast concatenation
    day_cell_list = []
    seg_daily_pings_list = []
    seg_daily_users_list = []
    seg_cells_list = []
    seg_ts_list = []

    emg_daily_pings_list = []
    emg_daily_users_list = []
    emg_cells_list = []

    chunk_idx = 0
    for df in chunks(path):
        chunk_idx += 1
        print(f"  Procesando chunk {chunk_idx}...")
        valid = df.dropna(subset=["user_id", "day", "timeslot", "x", "y"]).copy()
        valid = valid[(valid["day"].between(0, 74)) & (valid["timeslot"].between(0, 47)) & (valid["x"].between(1, 200)) & (valid["y"].between(1, 200))]
        if len(valid) == 0:
            continue

        valid["segment"] = valid["user_id"].map(user_to_seg).fillna("Activo")
        if user_to_emg:
            valid["response_type"] = valid["user_id"].map(user_to_emg).fillna("Indeterminado")
        else:
            valid["response_type"] = "Indeterminado"

        # 1. Day cells
        day_cell_list.append(valid.groupby(["day", "x", "y"]).size().reset_index(name="pings"))

        # 2. Segment daily pings & users
        seg_daily_pings_list.append(valid.groupby(["segment", "day"]).size().reset_index(name="pings"))
        seg_daily_users_list.append(valid[["segment", "day", "user_id"]].drop_duplicates())

        # 3. Segment cell counts
        seg_cells_list.append(valid.groupby(["segment", "x", "y"]).size().reset_index(name="pings"))

        # 4. Segment timeslots
        seg_ts_list.append(valid.groupby(["segment", "timeslot"]).size().reset_index(name="pings"))

        # Emergency
        if user_to_emg:
            emg_daily_pings_list.append(valid.groupby(["response_type", "day"]).size().reset_index(name="pings"))
            emg_daily_users_list.append(valid[["response_type", "day", "user_id"]].drop_duplicates())
            emg_cells_list.append(valid.groupby(["response_type", "x", "y"]).size().reset_index(name="pings"))

    print(f"  Agregando y guardando archivos de caché para {label}...")

    # 1. Day cell counts
    if day_cell_list:
        day_cell_df = pd.concat(day_cell_list).groupby(["day", "x", "y"])["pings"].sum().reset_index()
    else:
        day_cell_df = pd.DataFrame(columns=["day", "x", "y", "pings"])
    day_cell_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_day_cell_counts.csv"), index=False)

    # 2. Segment daily
    if seg_daily_pings_list:
        seg_daily_pings_df = pd.concat(seg_daily_pings_list).groupby(["segment", "day"])["pings"].sum().reset_index()
        seg_daily_users_df = pd.concat(seg_daily_users_list).drop_duplicates().groupby(["segment", "day"])["user_id"].size().reset_index(name="active_users")
        seg_daily_df = pd.merge(seg_daily_pings_df, seg_daily_users_df, on=["segment", "day"], how="outer").fillna(0)
    else:
        seg_daily_df = pd.DataFrame(columns=["segment", "day", "pings", "active_users"])
    seg_daily_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_segment_daily.csv"), index=False)

    # 3. Segment cell counts
    if seg_cells_list:
        seg_cell_df = pd.concat(seg_cells_list).groupby(["segment", "x", "y"])["pings"].sum().reset_index()
    else:
        seg_cell_df = pd.DataFrame(columns=["segment", "x", "y", "pings"])
    seg_cell_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_segment_cell_counts.csv"), index=False)

    # 4. Segment timeslot
    if seg_ts_list:
        seg_ts_df = pd.concat(seg_ts_list).groupby(["segment", "timeslot"])["pings"].sum().reset_index()
    else:
        seg_ts_df = pd.DataFrame(columns=["segment", "timeslot", "pings"])
    seg_ts_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_segment_timeslot.csv"), index=False)

    # 5 & 6. Emergency files
    if "Dataset 2" in label:
        if emg_daily_pings_list:
            emg_daily_pings_df = pd.concat(emg_daily_pings_list).groupby(["response_type", "day"])["pings"].sum().reset_index()
            emg_daily_users_df = pd.concat(emg_daily_users_list).drop_duplicates().groupby(["response_type", "day"])["user_id"].size().reset_index(name="active_users")
            emg_daily_df = pd.merge(emg_daily_pings_df, emg_daily_users_df, on=["response_type", "day"], how="outer").fillna(0)
        else:
            emg_daily_df = pd.DataFrame(columns=["response_type", "day", "pings", "active_users"])
        emg_daily_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_response_daily.csv"), index=False)

        if emg_cells_list:
            emg_cell_df = pd.concat(emg_cells_list).groupby(["response_type", "x", "y"])["pings"].sum().reset_index()
        else:
            emg_cell_df = pd.DataFrame(columns=["response_type", "x", "y", "pings"])
        emg_cell_df.to_csv(os.path.join(CACHE_DIR, f"{tag_name}_response_cell_counts.csv"), index=False)
    else:
        pd.DataFrame(columns=["response_type", "day", "pings", "active_users"]).to_csv(os.path.join(CACHE_DIR, f"{tag_name}_response_daily.csv"), index=False)
        pd.DataFrame(columns=["response_type", "x", "y", "pings"]).to_csv(os.path.join(CACHE_DIR, f"{tag_name}_response_cell_counts.csv"), index=False)

    print(f"Caché de cross-filtering para {label} generado con éxito.")


def prepare_all():
    prepare_poi_cache()
    for label, filename in DATASETS.items():
        path = os.path.join(BASE_DIR, filename)
        if os.path.exists(path):
            prepare_dataset(label, path)
            prepare_weekly_cache(label, path)
            prepare_crossfilter_cache(label, path)



def tag(label):
    label_map = {
        "Dataset 1 - Usual": "Dataset 1 - BAU",
        "Dataset 2 - Usual + emergencia": "Dataset 2 - BAU + emergencia"
    }
    mapped = label_map.get(label, label)
    return mapped.replace(" ", "_").replace("-", "_").replace("+", "_")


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
            "cómo verla": "Emergencia → boxplot de radio de giro Usual vs emergencia.",
            "criterio simple": "Si la mediana de emergencia baja respecto a Usual, hay contracción espacial descriptiva."
        },
        {
            "hipótesis": "H6: Muchos usuarios pasan una gran proporción de pings en su celda dominante o 'hogar'.",
            "cómo verla": "Usuario → histograma de proporción en celda dominante.",
            "criterio simple": "Si gran masa está cerca de 0.5 o más, hay fuerte fijeza espacial."
        }
    ]
    return pd.DataFrame(rows)
