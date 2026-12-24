# Minima

**Which measurements can a researcher skip, and what does it cost to check?**

[Research note](docs/research.md) · [Two-minute demo](https://youtu.be/qNLmdORsUG8) · [Hackathon pitch](https://youtu.be/Op6J6MEo3DE) · [Study data and methods](benchmark/README.md)

Suppose you need the optical response of an aluminum film at 297 wavelengths. In one replay, Minima read 48 values to fit a model, requested 25 more, and checked 30 predictions at random. It returned **103 measurements and 194 predictions**. On five other studies it ended up measuring everything.

Minima is a research prototype for completing finite tables. It selects a measurement budget, freezes its predictions and checks a fresh random sample. If the check fails, it requests all remaining readings. Each output row says whether its value was measured or predicted.

## Reproduce the score

From the repository root, run this command with Python 3.10 or later. It uses only the standard library and works offline.

```sh
python3 benchmark/reproduce.py
```

This recalculates the budget decisions, audit risks and scores from [720 recorded routes](benchmark/receipts.csv). To refit the models from measurements, see [Run the algorithm](#run-the-algorithm).

![C4 saved 26.69% on average in twelve archived studies, with no savings in five.](docs/results.svg)

## What we found

We tested the hackathon version, **C4**, on twelve historical datasets held out from training. We knew the data sources. Each study contributed ten starts and received equal weight. Every reading counted, including pilot, extra batch, audit and completion. The reference cost is reading every condition in the table.

| Question | Result |
|---|---|
| How many readings did C4 save? | **26.69%** on recorded draws. Its predecessor saved 19.89% on the same starts. |
| How often did it fall back? | It completed all measurements in 59 of 120 runs. Five studies had zero savings. |
| Did choosing a batch help? | Expected savings were 25.38% versus 23.64% for the best fixed batch. The advantage reversed when one study was removed. |
| Did the checks work? | 61 runs retained predictions. None exceeded the specified error limit. |
| Which targets did we miss? | We aimed for 30% savings and 80% coverage of our savings forecasts. Observed coverage was 76.67%. |

**Limits.** These counts describe archived readings. A single instrument scan may return many of them at once. We have yet to measure lab time, cost or prospective performance. A [post-event control](baseline/README.md) saved 11.24% in expectation across the panel, yet beat C4 on the aluminum curve (65.32% vs 61.68%).

## Run the algorithm

Use Python 3.12 on macOS or Linux with a C++17 compiler. The synthetic demo and the aluminum spectrum run offline once dependencies are installed.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r c4/requirements.txt
python c4/demo.py
python c4/demo.py --fault
python c4/refit.py
```

The second run forces an audit failure so you can see the fallback. The third fits C4 on ten starts of the bundled spectrum. For the simple control, run `python3 baseline/interpolate.py`.

| Explore | What you can verify |
|---|---|
| [Full replay](benchmark/recheck/README.md) | Prepare the twelve source tables locally and refit all 120 selected C4 runs. |
| [Your own design](c4/README.md) | Request readings in batches, lock predictions, draw an audit and export a completed CSV. |
| [Mathematical framework](docs/research.md) | See a lower bound and a matching algorithm, then derive the single-audit rule. |
| [Later analysis](exploratory/README.md) | Check the arithmetic behind the exploratory 29.6% estimate on reused studies. |
| [Tests](verify.py) | Run `python3 verify.py` offline, or `python verify.py --full` in the environment above. |

## What the audit guarantees

For a fixed table, set an absolute error tolerance in advance. Freeze the model, pool and audit rule before sampling uniformly without replacement. The probability of **both** accepting and leaving more than 10% of the unmeasured predictions outside tolerance is at most 5% per run. This does not imply 95% accuracy for any row or a 5% error rate conditional on acceptance. Always reserve enough budget to finish the table.

## Project

Eric and Kathleen · Team PuppyParents · AI for Science · Christmas Final Hack 2026

Third place and Audience Choice Award. Eric led mathematical modeling and Kathleen led experimental evaluation. We used ChatGPT, Codex and Claude to assist with research, implementation and review. The project began with pre-event brainstorming and exploratory scripts. The competition produced the C4 workflow, analysis and demo.

Original code and documentation are available under the [MIT License](LICENSE). [Data sources and terms](NOTICE.md) apply separately. If you have a dataset where skipping a reading would save real work, we would welcome an issue describing the task, tolerance and cost model. Please keep sensitive data out of public issues.
