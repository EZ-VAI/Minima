# C4 · Decide which measurements to request

This is the live C4 algorithm from Minima's hackathon entry, extracted into a standalone directory. It works on a fixed list of experimental conditions. It predicts a value for each unmeasured condition and draws a fresh sample to check those predictions. A failed check triggers full measurement.

## Run the synthetic example

Use CPython 3.12 on macOS or Linux with a C++17 compiler called `c++`. From the repository root, create a virtual environment and install the tested dependency versions.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r c4/requirements.txt
python -B c4/demo.py
python -B c4/demo.py --fault
python -B c4/test_c4.py -v
```

The driver compiles the included C++ fitting engine into a temporary directory. No network, API key or external data are needed after installation. Keep Python assertions enabled.

The [demo](demo.py) uses 420 points on a quadratic curve with absolute tolerance 0.1. The driver receives only the input coordinates and values that it explicitly requests. A typical run measures 48 pilot points and 30 audit points, leaving 342 predictions. This deliberately easy example checks the mechanics of the workflow. It does not estimate performance on new scientific studies. Each draw is fresh. The second invocation injects incorrect audit readings to demonstrate the full-cost fallback.

Pass `--keep my-demo` to keep the session snapshots, receipt and completed CSV. Use a fresh directory for each run. Tests also enumerate all possible population miss counts for selected pool sizes to check the audit failure probability.

## Algorithm

1. Draw 48 pilot indices. Compare candidate predictive models by cross-validation on measured responses. The [learner](learn.py) combines polynomial, kernel, local and curve models. [Additional candidates](expanded.py) encode assumptions such as periodicity.
2. Choose an immediate audit, a small batch or a larger batch. The [pricing model](value.py) fits two ExtraTrees ensembles to included development statistics. [Active selection](active.py) weighs distance, model disagreement and predicted risk. Refit after an extra batch and select the pool size and audit terms.
3. Lock the predictions, proposed pool and audit criteria before sampling. Draw a uniform random subset of that pool without replacement. No refitting is allowed after this point.
4. Count errors above the absolute tolerance. If the audit passes, measure any remaining conditions outside the pool. Otherwise measure every outstanding condition. The output records which rows were measured and which were predicted.

### What the audit guarantees

For a fixed finite table, an independently drawn audit and one execution, the probability of **releasing predictions with more than 10% of the unmeasured values outside tolerance** is at most 5%. This is a joint probability of releasing and being wrong. It does not imply 95% conditional accuracy among accepted runs, per-row confidence or simultaneous control over repeated sessions.

For a frozen pool of size M with K unknown errors and sample size m, the number of observed errors X is hypergeometric. The [policy](policy.py) chooses an acceptance threshold using an exact integer tail check. The [audit](audit.py) also inverts the lower tail at the observed count to obtain an upper confidence limit U on K. A release requires both threshold acceptance and `10 × (U − X) ≤ M − m`. The learned budget forecast is separate from this test. Its empirical interval is not a certified confidence bound.

## Use a different design

Prepare `design.json` with exactly three fields. Supply a list of numeric feature names (`columns`), at least 160 distinct finite coordinate vectors (`candidates`) and a prespecified positive absolute error `tolerance`. Supply no outcomes or features derived from them. This generates the demo's unlabeled design.

```sh
python -c 'import json; print(json.dumps(dict(columns=["x"],candidates=[[i/419] for i in range(420)],tolerance=0.1)))' > design.json
python -B c4/live.py init session design.json --seed 6
python -B c4/live.py status session
```

Each command returns a JSON record with the current `phase`, `snapshot` directory and `hash`. In a study, save the hash externally at each step. Replace `HASH` below with the most recent value. The optional initialization seed fixes only the pilot.

| Phase | Next step |
| --- | --- |
| `pilot`, `fill`, `audit`, `completion` | Copy the snapshot's `next.csv` to `filled.csv`. Fill only its value column for the full batch. Run `python -B c4/live.py submit session filled.csv --expect HASH`. |
| `locked` | Retain `frozen.csv` and the pool hash. Keep predictions hidden from the operator. Run `python -B c4/live.py draw session --expect HASH` exactly once. |
| `done` | Read the final snapshot's `completed.csv` and `receipt.json`. Verify that paid and saved counts sum to the design size. |

A session can skip fill or completion. Keep all recorded batches and never reroll a rejected audit. Local hashes detect accidental edits but a custodian must prevent session resets. Plan for full measurement before starting. Distinct rows are the accounting unit. Time, money, preparation and repeated assays are not measured here. Drift, measurement noise that changes the target on repeat reads, or selection based on withheld outcomes may invalidate the fixed-table setup.

## Release scope

The implementation preserves the pilot, follow-up decisions, fitted predictions, pool pricing, acceptance check and fallback. The public extraction removes C3, unrelated benchmark paths, the geometry-only ablation, and inactive solver branches. It uses a single-directory layout and a standalone C++ source, so snapshot hashes differ from those in the original project. CLI sessions use C4 by default.

The included `archive4.jsonl` and `crossfit.jsonl` are model-training summaries generated by the team for 46 development studies with 12 starts each. They hold diagnostic features, aggregate error counts or cross-fitted route values, study identifiers and run metadata. They contain no raw study tables or C4 evaluation labels. Training the ensembles from these summaries is part of the live workflow. The [optional refit](../benchmark/recheck/README.md) uses these summaries to rerun the historical evaluation panel. Reconstructing the development summaries themselves is outside the scope of the release.
