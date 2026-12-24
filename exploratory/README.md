# Where does 29.6% come from?

After the competition we changed the fitting procedure, the selection of candidate predictions and the audit policy. We had already seen both panels. We evaluated one combination on the same archived tasks and averaged over the possible random audit outcomes at each start.

| Previously used panel | Studies | Starts | Mean expected share of readings saved |
|---|---:|---:|---:|
| C3 development panel | 12 | 120 | 21.0719% |
| C4 evaluation panel, subsequently reused | 12 | 120 | 38.1736% |
| All studies, equal weight | 24 | 240 | 29.6227% |

These are panel names. Both rows use the same later procedure. The C3 studies had also contributed to training the original C4 selector. The combined number describes these archives and carries no independent evidence of generalization. Comparing it to 26.69% would change the method, the evaluation set and the statistic at the same time.

## Check the arithmetic

Run `python3 exploratory/aggregate.py`. Each row of [starts.csv](starts.csv) records the panel, study identifier, starting seed, table size and expected count of qualifying skips. Fractional counts arise from averaging over the audit, including rejection, completion and loss of credit for unsafe releases. The export retains twelve decimal places. The script divides each count by the full table size, averages starts within each study and gives every study one vote.

The supplied records support **aggregation only**. The fit, candidates and later audit schedules are outside this release. The [main evaluation](../benchmark/README.md) has more detailed records that allow independent checking of route choices and audit probabilities. A fresh panel with the whole policy frozen in advance is needed to estimate out-of-sample savings.
