"""
EDA algorithms — Iterations 1 & 2
All heavy computations are chunk-based and write to cache_yjmob/ on first run.
"""
import os
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

from yjmob_data import (
    BASE_DIR,
    CACHE_DIR,
    DATASETS,
    available_labels,
    chunks,
    load_csv,
    tag,
)

# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------

def _load_analytics(label, suffix):
    path = os.path.join(CACHE_DIR, f"{tag(label)}_{suffix}.csv")
    if not os.path.exists(path):
        return pd.DataFrame()
    return pd.read_csv(path)


# ===========================================================================
# ITERATION 1 — Individual mobility profiles
# ===========================================================================

def compute_mobility_segments(label):
    """
    Algorithm 1 – 4 mobility archetypes from cached metrics.

    Rules (applied in order, first match wins):
      Anclado   : home_ratio >= 0.65  AND unique_cells < 30
      Nomade    : rg_km > 15          OR  unique_cells > 120
      Rutinario : home_ratio >= 0.40  AND rg_km < 5
      Activo    : everything else

    Output: user_id, home_ratio, unique_cells, rg_km, segment
    """
    out = os.path.join(CACHE_DIR, f"{tag(label)}_mobility_segments.csv")
    if os.path.exists(out):
        return pd.read_csv(out)

    home  = load_csv(label, "home_ratio")   # user_id, home_ratio
    ucell = load_csv(label, "user_cells")   # user_id, unique_cells
    rg    = load_csv(label, "rg")           # period, user_id, rg_km, pings
    if any(df.empty for df in [home, ucell, rg]):
        return pd.DataFrame()

    rg_bau = (
        rg[rg["period"].str.contains("BAU", na=False)]
        .groupby("user_id")["rg_km"]
        .mean()
        .reset_index(name="rg_km")
    )

    m = home.merge(ucell, on="user_id").merge(rg_bau, on="user_id", how="left")
    m["rg_km"] = m["rg_km"].fillna(0.0)

    def _classify(r):
        if r.home_ratio >= 0.65 and r.unique_cells < 30:
            return "Anclado"
        if r.rg_km > 15 or r.unique_cells > 120:
            return "Nomade"
        if r.home_ratio >= 0.40 and r.rg_km < 5:
            return "Rutinario"
        return "Activo"

    m["segment"] = m.apply(_classify, axis=1)
    m.to_csv(out, index=False)
    return m


def compute_location_entropy(label, path):
    """
    Algorithm 2 – Shannon entropy H(u) of cell visit distribution per user.

    H(u) = -∑ p_i · log2(p_i)   where p_i = pings_in_cell_i / total_pings_u
    H_norm = H / log2(n_cells)   — 0 = always same cell; 1 = perfectly uniform

    Chunk-based: reads raw CSV once, accumulates Counter per user.
    For Dataset 1 (100 k users, 111 M rows) expect ~10-20 min on first run.
    """
    out = os.path.join(CACHE_DIR, f"{tag(label)}_entropy.csv")
    if os.path.exists(out):
        return pd.read_csv(out)

    user_cell: dict[int, Counter] = defaultdict(Counter)

    for df in chunks(path):
        df["cell"] = df["x"].astype("int32") * 1000 + df["y"].astype("int32")
        for uid, grp in df.groupby("user_id"):
            for cell, cnt in grp["cell"].value_counts().items():
                user_cell[int(uid)][int(cell)] += int(cnt)

    rows = []
    for uid, ctr in user_cell.items():
        arr = np.fromiter(ctr.values(), dtype=float)
        N = arr.sum()
        p = arr / N
        H = float(-np.dot(p, np.log2(np.where(p > 0, p, 1.0))))
        n = len(arr)
        H_max = np.log2(n) if n > 1 else 1.0
        rows.append({
            "user_id": uid,
            "entropy": round(H, 4),
            "entropy_norm": round(H / H_max, 4),
            "n_cells": n,
        })

    result = pd.DataFrame(rows).sort_values("user_id").reset_index(drop=True)
    result.to_csv(out, index=False)
    return result


def compute_temporal_profile(label, path):
    """
    Algorithm 3 – Temporal activity window per user.

    For each user: compute peak timeslot (mode) and classify:
      Nocturno   : peak_hour  0-5
      Madrugador : peak_hour  6-11
      Diurno     : peak_hour 12-17
      Vespertino : peak_hour 18-23

    Also stores mean_timeslot and std_timeslot (spread of activity in the day).
    Chunk-based, writes once to cache.
    """
    out = os.path.join(CACHE_DIR, f"{tag(label)}_temporal_profile.csv")
    if os.path.exists(out):
        return pd.read_csv(out)

    ts_ctr: dict[int, Counter] = defaultdict(Counter)

    for df in chunks(path):
        for uid, grp in df.groupby("user_id"):
            for ts, cnt in grp["timeslot"].value_counts().items():
                ts_ctr[int(uid)][int(ts)] += int(cnt)

    rows = []
    for uid, ctr in ts_ctr.items():
        arr_ts = np.fromiter(ctr.keys(),   dtype=float)
        arr_n  = np.fromiter(ctr.values(), dtype=float)
        peak_ts   = int(arr_ts[arr_n.argmax()])
        peak_hour = peak_ts // 2
        mean_ts   = float(np.average(arr_ts, weights=arr_n))
        std_ts    = float(np.sqrt(np.average((arr_ts - mean_ts) ** 2, weights=arr_n)))

        if peak_hour < 6:
            atype = "Nocturno"
        elif peak_hour < 12:
            atype = "Madrugador"
        elif peak_hour < 18:
            atype = "Diurno"
        else:
            atype = "Vespertino"

        rows.append({
            "user_id": uid,
            "peak_timeslot": peak_ts,
            "peak_hour": peak_hour,
            "mean_timeslot": round(mean_ts, 2),
            "std_timeslot": round(std_ts, 2),
            "activity_type": atype,
        })

    result = pd.DataFrame(rows).sort_values("user_id").reset_index(drop=True)
    result.to_csv(out, index=False)
    return result


# ===========================================================================
# ITERATION 2 — Emergency impact & spatial-POI analysis
# ===========================================================================

def compute_emergency_delta(label):
    """
    Algorithm 4 – Per-user RG change: BAU → Emergency.

    Only meaningful for Dataset 2 (has two distinct periods).
    Pivots rg.csv on period, computes:
      delta_rg     = rg_emergency − rg_bau
      delta_rg_pct = 100 × delta_rg / rg_bau
      response_type:
        Contractor (< −20 %) → contracted mobility
        Estable    (± 20 %)  → unchanged
        Expander   (> +20 %) → expanded mobility
    """
    out = os.path.join(CACHE_DIR, f"{tag(label)}_emergency_delta.csv")
    if os.path.exists(out):
        return pd.read_csv(out)

    rg = load_csv(label, "rg")
    if rg.empty or rg["period"].nunique() < 2:
        return pd.DataFrame()

    pivot = (
        rg.groupby(["user_id", "period"])["rg_km"]
        .mean()
        .unstack(fill_value=np.nan)
    )
    bau_col = next((c for c in pivot.columns if "BAU" in str(c)), None)
    emg_col = next(
        (c for c in pivot.columns if "emergencia" in str(c).lower() or "Emergencia" in str(c)),
        None,
    )
    if bau_col is None or emg_col is None:
        return pd.DataFrame()

    pivot = pivot[[bau_col, emg_col]].dropna()
    pivot.columns = ["rg_bau", "rg_emergency"]
    pivot["delta_rg"]     = pivot["rg_emergency"] - pivot["rg_bau"]
    pivot["delta_rg_pct"] = 100.0 * pivot["delta_rg"] / pivot["rg_bau"].replace(0, np.nan)

    def _rtype(pct):
        if pd.isna(pct):
            return "Indeterminado"
        if pct < -20:
            return "Contractor"
        if pct > 20:
            return "Expander"
        return "Estable"

    pivot["response_type"] = pivot["delta_rg_pct"].apply(_rtype)
    pivot = pivot.reset_index()
    pivot.to_csv(out, index=False)
    return pivot


def compute_poi_affinity(label):
    """
    Algorithm 5 – POI-theme affinity weighted by cell activity.

    Groups 85 POI categories into 6 themes, then computes:
      score = Σ(theme_POI_count × cell_pings) / Σ(cell_pings)
    across all cells, giving a ping-weighted measure of what kind of
    places dominate mobility in this dataset.
    """
    out = os.path.join(CACHE_DIR, f"{tag(label)}_poi_affinity.csv")
    if os.path.exists(out):
        return pd.read_csv(out)

    cell_counts = load_csv(label, "cell_counts")
    poi_path = os.path.join(BASE_DIR, "cell_POIcat.csv")
    cat_path = os.path.join(BASE_DIR, "POI_datacategories.csv")
    if cell_counts.empty or not os.path.exists(poi_path):
        return pd.DataFrame()

    poi  = pd.read_csv(poi_path)   # x, y, POIcategory, POI_count
    cats = pd.read_csv(cat_path)   # single column of category names, 1-based index
    cats["POIcategory"] = range(1, len(cats) + 1)
    cat_name_col = cats.columns[0]

    THEME_KEYWORDS = {
        "Ocio/Gastronomia": ["restaurant", "bar", "café", "cafe", "food", "diner",
                             "bakery", "fast food", "ramen", "pizza", "bbq", "pub",
                             "karaoke", "beer", "sweets", "tea salon", "wine",
                             "entertainment", "amusement", "theme park", "disco"],
        "Salud":            ["hospital", "pharmacy", "drug store", "chiropractic",
                             "elderly", "clinic", "vet"],
        "Comercio":         ["shop", "store", "mall", "grocery", "recycle", "clothes",
                             "electronics", "glasses", "interior", "sports store",
                             "retail", "building material", "gardening"],
        "Transporte":       ["transit", "station", "parking", "port", "driving"],
        "Educacion":        ["school", "kindergarten", "cram", "university", "research"],
    }

    def _theme(name):
        n = str(name).lower()
        for theme, kws in THEME_KEYWORDS.items():
            if any(k in n for k in kws):
                return theme
        return "Otro"

    cats["theme"] = cats[cat_name_col].apply(_theme)
    poi = poi.merge(cats[["POIcategory", "theme"]], on="POIcategory", how="left")
    poi["theme"] = poi["theme"].fillna("Otro")

    cell_theme = (
        poi.groupby(["x", "y", "theme"])["POI_count"]
        .sum()
        .reset_index()
        .pivot_table(index=["x", "y"], columns="theme", values="POI_count", fill_value=0)
        .reset_index()
    )

    merged = cell_counts.merge(cell_theme, on=["x", "y"], how="left")
    theme_cols = [c for c in merged.columns if c not in ["x", "y", "pings"]]
    for c in theme_cols:
        merged[c] = merged[c].fillna(0.0)

    total_pings = merged["pings"].sum()
    rows = []
    for tc in theme_cols:
        score = (merged[tc] * merged["pings"]).sum() / total_pings if total_pings else 0
        rows.append({"tema_poi": tc, "score_ponderado": round(float(score), 4)})

    result = pd.DataFrame(rows).sort_values("score_ponderado", ascending=False)
    result.to_csv(out, index=False)
    return result


def compute_spatial_concentration(label):
    """
    Algorithm 6 – Gini coefficient of cell pings (spatial inequality).

    Gini = 0  →  all cells receive equal pings (perfect dispersion)
    Gini = 1  →  one cell monopolises all pings (extreme concentration)

    Also computes the top-1/5/10/20 % cell share for a Lorenz-curve summary.
    """
    out = os.path.join(CACHE_DIR, f"{tag(label)}_spatial_concentration.csv")
    if os.path.exists(out):
        return pd.read_csv(out)

    cell = load_csv(label, "cell_counts")
    if cell.empty:
        return pd.DataFrame()

    arr = np.sort(cell["pings"].values.astype(float))
    n = len(arr)
    total = arr.sum()

    # Gini via the sorted-cumsum formula
    cumsum = np.cumsum(arr)
    gini = float((2 * cumsum.sum()) / (n * total) - (n + 1) / n)

    # Lorenz: share of pings in top k% of cells
    def top_share(pct):
        k = max(1, int(np.ceil(n * pct / 100)))
        return float(arr[-k:].sum() / total)

    rows = [
        {"metrica": "Gini (celdas vs pings)",     "valor": round(gini, 4)},
        {"metrica": "Share top 1 % de celdas",    "valor": round(top_share(1), 4)},
        {"metrica": "Share top 5 % de celdas",    "valor": round(top_share(5), 4)},
        {"metrica": "Share top 10 % de celdas",   "valor": round(top_share(10), 4)},
        {"metrica": "Share top 20 % de celdas",   "valor": round(top_share(20), 4)},
        {"metrica": "Total celdas activas",        "valor": int(n)},
    ]
    result = pd.DataFrame(rows)
    result.to_csv(out, index=False)
    return result


# ===========================================================================
# Orchestration
# ===========================================================================

def prepare_fast_analytics(label):
    """Run all algorithms that only need cached CSV files (seconds)."""
    compute_mobility_segments(label)
    compute_emergency_delta(label)
    compute_poi_affinity(label)
    compute_spatial_concentration(label)


def prepare_chunk_analytics(label):
    """
    Run chunk-based algorithms that need the raw CSV.
    Only executes if the cache file is absent.
    For Dataset 1 (111 M rows) expect ~10-20 min total on first run.
    """
    fname = DATASETS.get(label, "")
    path  = os.path.join(BASE_DIR, fname)
    if not os.path.exists(path):
        return

    entropy_out  = os.path.join(CACHE_DIR, f"{tag(label)}_entropy.csv")
    temporal_out = os.path.join(CACHE_DIR, f"{tag(label)}_temporal_profile.csv")

    if not os.path.exists(entropy_out):
        compute_location_entropy(label, path)
    if not os.path.exists(temporal_out):
        compute_temporal_profile(label, path)


def prepare_all_analytics():
    """Called from create_app(); runs fast analytics for all available labels."""
    for label in available_labels():
        prepare_fast_analytics(label)
    # Chunk-based analytics are triggered lazily per label when the tab is visited,
    # or call prepare_chunk_analytics(label) manually for a full precompute.
