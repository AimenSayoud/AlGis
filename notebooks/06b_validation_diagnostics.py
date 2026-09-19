# ---
# jupyter:
#   jupytext:
#     text_representation: {extension: .py, format_name: percent}
#   kernelspec: {display_name: alger3d, language: python, name: alger3d}
# ---

# %% [markdown]
# # P6b — Validation and the RQ1 diagnostics
#
# The contribution of the project is not "global products are poor in a medina" — that
# is expected. It is **why**: error modelled as a function of terrain slope, canyon
# ratio, compactness, party walls, footprint size and merged-block status.
#
# Everything reported here comes from the **`test`** split. Parameters were chosen on
# `tune` in P5 and nothing is re-chosen now.
#
# Tickets `R-003`, `R-004`, `R-005`. Gates **G2**, **G3**.

# %% tags=["parameters"]
PHASE = "p6b"
VARIANT = "research"

# %%
import geopandas as gpd
import numpy as np
import pandas as pd

from alger3d import registry
from alger3d.config import load_config
from alger3d.diagnostics import error_model, partial_dependence, univariate_effects
from alger3d.heights import ensemble
from alger3d.logging_utils import get_logger, write_run_metadata
from alger3d.morphometrics import hw_ratio
from alger3d.validation import calibration, metrics_table, split_reference

cfg = load_config()
log = get_logger(PHASE)
write_run_metadata(cfg, PHASE)
V = cfg["validation"]
DISTRICT = cfg.get("aoi.district_column")
SOURCES = ["h_ob25d", "h_gba", "h_glo_nd", "h_osm", "h_ens"]

buildings = gpd.read_parquet(cfg.path("processed", f"buildings_heights_{VARIANT}.parquet"))
reference = split_reference(
    pd.read_csv(cfg.path("raw", "reference", "reference_sample.csv")),
    tune_fraction=V["tune_fraction"],
    seed=cfg.seed,
    stratify_by=None,
)
data = reference.merge(buildings.drop(columns="geometry"), on="bid", how="left")
data = data[data["h_ref"].notna()]

# %% [markdown]
# `hw_ratio` is computed from the **reference** height, not a modelled one. Using a
# modelled height would put the error being explained inside the predictor explaining it.

# %%
data["hw_ratio"] = hw_ratio(data["h_ref"].to_numpy(), data["w_gap"].to_numpy())

test = data[data["split"] == "test"]
tune = data[data["split"] == "tune"]
log.info("%d assessed buildings: %d tune, %d test", len(data), len(tune), len(test))

# %% [markdown]
# ## Accuracy per district and source

# %%
table = metrics_table(
    test, SOURCES, ref_col="h_ref", by=DISTRICT, n_boot=V["n_bootstrap"], seed=cfg.seed
)
print(table.round(2).to_string(index=False))

registry.put_table(
    cfg,
    table,
    [DISTRICT, "source"],
    ["n", "bias", "mae", "rmse", "nmad", "mae_ci_lo", "mae_ci_hi"],
    prefix="p6",
    phase=PHASE,
    ndigits=2,
    note="held-out test split",
)

# %% [markdown]
# Sensitivity: the same table using confidence-A references only. If the conclusions
# move, the storey counts are carrying more uncertainty than `h_ref_unc` admits.

# %%
confident = test[test["confidence"] == "A"]
if len(confident) >= 10:
    table_a = metrics_table(
        confident, SOURCES, ref_col="h_ref", by=DISTRICT, n_boot=V["n_bootstrap"], seed=cfg.seed
    )
    registry.put_table(
        cfg,
        table_a,
        [DISTRICT, "source"],
        ["n", "mae"],
        prefix="p6.confidence_a",
        phase=PHASE,
        ndigits=2,
    )
    print(table_a.round(2).to_string(index=False))

# %% [markdown]
# ## Ensemble v2 — weights fitted on `tune`, evaluated on `test`
#
# Inverse MAE per source, measured on the tuning half only.

# %%
weights = {}
for source in SOURCES[:-1]:
    from alger3d.validation import metrics

    mae = metrics(tune[source], tune["h_ref"])["mae"]
    weights[source] = 0.0 if not np.isfinite(mae) or mae <= 0 else 1.0 / mae
log.info("weights from the tune split: %s", {k: round(v, 3) for k, v in weights.items()})

weighted = ensemble(test, SOURCES[:-1], weights=weights)
test = test.assign(h_ens_v2=weighted.h_ens)

# %% [markdown]
# ## Gate G2 — does the ensemble beat the best single source?

# %%
from alger3d.validation import metrics

scores = {source: metrics(test[source], test["h_ref"])["mae"] for source in SOURCES[:-1]}
scores["h_ens"] = metrics(test["h_ens"], test["h_ref"])["mae"]
scores["h_ens_v2"] = metrics(test["h_ens_v2"], test["h_ref"])["mae"]

best_single = min(
    (v for k, v in scores.items() if k.startswith("h_") and "ens" not in k), default=float("nan")
)
best_ensemble = min(scores["h_ens"], scores["h_ens_v2"])
passed_g2 = best_ensemble < best_single
log.info(
    "G2: best ensemble MAE %.2f m vs best single source %.2f m — %s",
    best_ensemble,
    best_single,
    "ensemble wins" if passed_g2 else "single source wins",
)

registry.put(cfg, "p6.gate_g2.best_single_mae", round(best_single, 2), PHASE)
registry.put(cfg, "p6.gate_g2.best_ensemble_mae", round(best_ensemble, 2), PHASE)
registry.put(cfg, "gates.g2.passed", bool(passed_g2), PHASE)

# %% [markdown]
# ## Is `h_sd` an uncertainty, or only a disagreement?

# %%
calib = calibration(test["h_ens"], test["h_ref"], test["h_sd"])
log.info(
    "%.1f%% of references fall within ±1σ (calibrated band %s)",
    100 * calib["share_within"],
    V["calibration_target"],
)

registry.put(cfg, "p6.all.h_ens.calibration_share", round(calib["share_within"], 3), PHASE)
registry.put(cfg, "validation.calibration_target_lo", V["calibration_target"][0], PHASE)
registry.put(cfg, "validation.calibration_target_hi", V["calibration_target"][1], PHASE)

# %% [markdown]
# ## Gate G3 — is the medina a different regime, or just noisier?

# %%
casbah_mae = table.query(f"{DISTRICT} == 'casbah' and source == 'h_ens'")["mae"].iloc[0]
other_mae = table.query(f"{DISTRICT} != 'casbah' and {DISTRICT} != 'all' and source == 'h_ens'")[
    "mae"
].mean()
ratio = casbah_mae / other_mae
passed_g3 = ratio > cfg.get("gates.g3_casbah_mae_ratio")
log.info(
    "G3: Casbah MAE is %.2f× the non-Casbah mean — %s",
    ratio,
    "run the full diagnostic model" if passed_g3 else "per-building model everywhere",
)

registry.put(cfg, "p6.gate_g3.casbah_mae_ratio", round(ratio, 2), PHASE)
registry.put(cfg, "gates.g3.passed", bool(passed_g3), PHASE)

# %% [markdown]
# ## RQ1 — the error models
#
# The predictor count is matched to the sample size rather than the ambition. With the
# street-level reference alone (n ≈ 60) that means three or four predictors and
# univariate effects carrying the argument; with a VHR reference (P10) the full model
# becomes defensible.

# %%
models = {}
for source in SOURCES:
    model = error_model(data, source, ref_col="h_ref")
    models[source] = model
    log.info(
        "%s: n=%d, predictors=%s %s",
        source,
        model.n,
        list(model.predictors),
        f"({model.note})" if model.note else "",
    )

    if model.bias_model is not None:
        coefficients = model.summary_frame()
        print(f"\n{source}\n{coefficients.round(3).to_string(index=False)}")
        for _, row in coefficients.iterrows():
            if row["term"] == "Intercept":
                continue
            term = row["term"].replace("(", "").replace(")", "")
            base = f"p6.diag.{source}.{term}"
            registry.put(cfg, f"{base}.coef", round(float(row["coef"]), 3), PHASE)
            registry.put(cfg, f"{base}.ci_lo", round(float(row["ci_lo"]), 3), PHASE)
            registry.put(cfg, f"{base}.ci_hi", round(float(row["ci_hi"]), 3), PHASE)
        registry.put(cfg, f"p6.diag.{source}.n", model.n, PHASE)

# %% [markdown]
# With a small reference, the univariate relationships are the honest presentation:
# clearly reported, one predictor at a time, with intervals.

# %%
for source in SOURCES:
    effects = univariate_effects(data, source, ref_col="h_ref")
    print(f"\n{source}\n{effects.round(3).to_string(index=False)}")
    registry.put_table(
        cfg,
        effects.assign(source=source),
        ["source", "predictor"],
        ["n", "slope", "ci_lo", "ci_hi", "p_value", "spearman_rho"],
        prefix="p6.univariate",
        phase=PHASE,
        ndigits=3,
    )

# %% [markdown]
# ## Figures

# %%
import matplotlib.pyplot as plt

from alger3d.viz import apply_style, error_by_group, error_vs_predictor, save_figure

apply_style()
fig, ax = plt.subplots(figsize=(6.5, 0.45 * len(table) + 1.2))
error_by_group(table, group_col=DISTRICT, metric="mae", ax=ax)
ax.set_title("Height error by district and source (test split)")
save_figure(fig, cfg, "p6", "error_by_district_source")

# %%
for predictor in ("slope_deg", "hw_ratio", "compactness", "shared_wall_ratio"):
    fig, ax = plt.subplots(figsize=(4.4, 3.2))
    model = models["h_ens"]
    dependence = (
        partial_dependence(model, data, predictor)
        if model.bias_model is not None and predictor in model.predictors
        else None
    )
    error_vs_predictor(data, "h_ens", predictor, ref_col="h_ref", partial=dependence, ax=ax)
    save_figure(fig, cfg, "p6", f"error_vs_{predictor}")

# %%
table.to_csv(cfg.path("outputs", "tables", "validation_metrics.csv"), index=False)
log.info("registry now holds %d keys", len(registry.keys(cfg)))
