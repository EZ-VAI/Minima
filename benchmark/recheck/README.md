# Refit C4 on the twelve studies

This optional replay rebuilds the selected C4 predictions, sample draws and fallback decisions. It uses the same 46-study training summaries as the live algorithm. The predecessor and counterfactual routes are available through the [scoring replay](../README.md).

**Before downloading**, check the [source terms](../../NOTICE.md). The carbonate source is limited to scientific research. Each loader downloads three external datasets to its own local cache and prepares the responses under `holdout/`. The cache and prepared tables are ignored by Git. The bundled aluminum example needs no downloads.

## Run

Use the [C4 environment](../../c4/README.md) and run from the repository root. Only the materials loader needs h5py. You may skip a group and run just a study you have prepared.

```sh
python -m pip install h5py==3.11.0
python benchmark/recheck/material/sources.py
python benchmark/recheck/field/sources.py
python benchmark/recheck/instrument/sources.py
python benchmark/recheck/bench/sources.py
python c4/refit.py --study all --strict
```

Use `python c4/refit.py --study mcpeak_al` for the standalone spectrum. For an existing cache with the same layout, supply `--data-root DIRECTORY` where DIRECTORY contains `recheck/GROUP/holdout/STUDY.csv`. Recheck the cached originals with the instructions in each group.

| Group | Study preparation |
|---|---|
| [material](material/README.md) | Metal turning, dilution enthalpy, magnetic cores |
| [bench](bench/README.md) | Heat capacity, gas solubility, vapor–liquid equilibrium |
| [field](field/README.md) | Ground motion, atmospheric pressure, radiocarbon |
| [instrument](instrument/README.md) | Optical and X-ray spectra, microwave resonator |

## Validation

The [manifest](panel.json) fixes source table digests, row counts and absolute tolerances. Every run starts with 48 readings selected by the original pilot seed. The predictor sees only the rows it acquires. The evaluator uses the complete table to count errors after the decisions finish. It compares the route, pool size, audit size and threshold, audit misses, pool misses and paid count against the corresponding archived record. This checks those fields, not bit-for-bit identity of every floating point prediction.

On the release machine (macOS, Python 3.12, pinned packages) all 120 selected starts matched when rebuilding from cached originals, with 26.69% average qualified savings. The `--strict` flag returns an error if any comparison differs. Check input versions, numeric libraries, floating point tie-breaking and compiler settings before interpreting differences on other machines. External hosts may move files. The loaders check their inputs and should stop on unexpected content.

The [audit seed](audit_seed.txt) is a public benchmark input, shared across candidate routes to reproduce a past draw. A new experiment must draw a fresh sample after locking the model. The [live driver](../../c4/live.py) does that separately.

Run the [post-event comparison](../../baseline/README.md) on the same prepared tables with `python baseline/panel.py`.
