# How little does an AI system need to know, measure and compute?

**Minima · Research note · Team PuppyParents · December 2026**

Eric and Kathleen · Christmas Final Hack · AI for Science

[Code and demo](../README.md) · [Study results](../benchmark/README.md) · [Optical control](../baseline/README.md) · [Later analysis](../exploratory/README.md)

## Abstract

A scientist needs a value at every condition in a finite design. A prediction can replace a reading only if there is a way to check the error at an acceptable cost. We study the roles of prior knowledge, observations and computation in that decision. We give an exact trade-off in a finite example, derive a risk bound for a single random audit, and test a strategy that chooses how many additional observations to buy after a pilot. The strategy saved **26.69% of readings** on average in a retrospective evaluation of 12 studies. Five studies saved none. The evaluation counts distinct archived responses. It leaves the cost and benefit of prospective laboratory use open.

This technical note adapts the hackathon write-up for a standalone code release. The interpolation control and the 24-study analysis were added after the event. This work has not been peer reviewed.

## 1. Fix the task before comparing methods

Consider possible systems $\theta$, their acceptable answers $G(\theta)$, the available experiments and the consequences of each outcome. Two systems that look identical to an algorithm must induce the same decisions given the same random choices. They can share a solution whenever their acceptable answers overlap. If they require incompatible answers, a reliable method needs some way to distinguish them.

For example, identifying a physical mechanism, selecting a design that meets a threshold and completing a table to a specified tolerance can all require different evidence. Even finding the best design once and certifying it are different tasks.

Fix a reliability requirement $\mathcal R$, a computation budget $C$, prior knowledge $K$ and an observation interface. Let $N_A$ be the reading budget required by strategy $A$ to meet the requirement. Use the same budget convention throughout one comparison, such as a worst-case cap or an expectation. Define

$$
N_\ast(C,K;\mathcal R)=\inf_{A\ \mathrm{admissible}} N_A(C,K;\mathcal R).
$$

A lower bound must cover every admissible strategy under those conditions. An executable strategy supplies an upper bound. When the two meet we know the minimum. For positive finite costs, $\eta_A=N_\ast/N_A$ measures efficiency relative to this task. If only bounds $L\le N_\ast\le U$ are known, efficiency lies between $L/N_A$ and $\min(1,U/N_A)$.

The frontier is a definition. Calculating it requires assumptions about each task. We have no exact $N_\ast$ for the twelve archived studies. We report the fraction of readings saved relative to measuring the full table there. We have no task-independent measure of intelligence.

### An exact trade-off

Suppose the target is one of $2^d$ labels. A truthful hint reveals the first $K$ bits. Each observation can answer one noiseless binary question. At the final stage the machine can verify at most $C\ge1$ candidate labels by exact equality and must obtain a positive check. It has enough memory to retain the prefix. Here $C$ counts final checks and all other internal operations are free.

After $n$ questions, there are at most $2^{K+n}$ different records. Each can finish successfully for at most $C$ labels, even if the checks are adaptive. For certain success we need $2^{K+n}C\ge2^d$. Conversely, ask for the next bits until the remaining block fits inside the verification budget, then check its members. This achieves the bound.

$$
N_\ast=\max\bigl(0,\ d-K-\lfloor\log_2 C\rfloor\bigr).
$$

With 64 labels, one known bit and four checks, exactly three more binary measurements suffice. Two leave at most eight records and can cover at most 32 labels. [Run the finite example](../examples/frontier.py) to verify the construction across budgets. This example counts a specific kind of computation. General machine time would require a different argument.

### The price of learning a pattern

Consider 22 designs, each with 14 conditions. The task requires measuring and reporting the peak for every design. Assume a unique peak in each row. Require correctness on every table in the specified family, with zero error and a worst-case reading budget. Allow arbitrary values and no smoothness.

| Trusted information | Exact minimum | Explanation |
|---|---:|---|
| Peak column given, shared by every design | 22 | Measure one peak per row. |
| Shared peak column guaranteed, location unknown | 35 | Measure all 14 entries of the first row and one entry in each of the remaining 21. |
| No assumption on the table | 308 | Any unread entry could be made the unique maximum in its row. |

For the middle row, let every row contain zero except for a one in the same unknown column. Any method can encounter 13 distinct losing columns before it finds the winning column, and it must measure all 22 winners. The lower bound $13+22$ meets the construction $14+21$. This is a mathematical example. Applying it to measured data requires evidence for the common peak assumption.

## 2. What does it cost to check a prediction?

C4 uses a different task. The goal is a completed table with a specified bound on the *fraction* of poor predictions. A method may measure the entire table if necessary. We count each distinct condition once, including everything used to learn, verify or replace a prediction.

Suppose a method has frozen a pool of $M$ predictions. Exactly $k$ are outside the prespecified absolute tolerance, with their positions unknown. Choose the sample size $m<M$ and acceptance threshold $e<m$ before the draw. A fresh uniform sample without replacement reveals $X$ misses. If $X\le e$, keep the remaining $M-m$ predictions. Otherwise measure the entire remainder. Always measure any rows outside the proposed pool.

The number of retained errors allowed is $b=\lfloor (M-m)/10\rfloor$. For this fixed table, $X$ is hypergeometric. The greatest probability of a bad release is

$$
\max_k \Pr_k(X\le e,\ k-X>b)=\Pr_{k=b+e+1}(X\le e).
$$

**Why the boundary suffices.** For $k\le b+e+1$, leaving too many errors implies passing the audit. Adding an error can only raise the chance of leaving too many. For $k\ge b+e+1$, passing implies leaving too many errors. Adding an error can only reduce the chance of passing. Couple the samples by using the same random ordering at every $k$. The two regimes agree at the boundary.

C4 accepts a design only when this maximum is at most 0.05. The sample is drawn after freezing the predictions, pool and test. Drawing again after a failure or tuning predictions on audit outcomes would change the guarantee. The bound applies to a **single joint event** per execution. The probability of a poor table conditional on acceptance can be higher. Individual predictions have no corresponding 95% guarantee.

**Example.** Set $M=224$, $m=30$ and $e=0$. Of 194 retained predictions, at least 20 misses would be too many. At the worst count, the probability that the audit sees zero misses is $\binom{204}{30}/\binom{224}{30}\approx0.04901$. See the [interpolation control](../baseline/README.md).

The statistical ingredients have a long history. [NIST's guide to acceptance sampling](https://www.itl.nist.gov/div898/handbook/pmc/section2/pmc22.htm) describes the sample-and-decide setting. [Waudby-Smith and Ramdas](https://arxiv.org/abs/2006.04347) study time-uniform inference without replacement. Here the algorithm selects one fixed audit after a learned pilot. The engineering question is whether the measurements saved exceed all the readings spent discovering and checking a pattern.

## 3. The C4 policy

1. Take 48 distinct readings. Compare predictive models on observed responses. Estimate risk for the remaining points and forecast the return from three actions.
2. Choose an immediate audit, a small batch (10% of remaining settings, capped at 128), or a dense batch (32%, capped at 1,200). Round batch sizes to the nearest integer. A tie rule favors lower costs. Select points using distance, estimated risk and model disagreement.
3. After a batch, refit from measured values. Choose the audit pool, predictions, sample size and allowed misses. Lock everything before drawing the sample.
4. Apply the audit above. Keep predictions only on the unmeasured portion of a passing pool. Mark every final value as measured or predicted.

The [implementation](../c4/README.md) trains its decision models using summaries of 46 development studies. Those summaries and the built-in model families supply prior information. The benchmark charges for the current table's readings. It excludes earlier model development, training computation and acquisition of historical studies.

## 4. What the evidence supports

The evaluation paired C3 and C4 on the same ten starting samples from each of twelve archived studies held out from C4 training. The team knew the data sources. Error tolerances were fixed for each study in its own units and require subject-matter validation. We assign zero savings to an unsafe release. We average the fraction saved over starts within each study and then across studies, weighting each study equally.

![Savings by study](results.svg)

C4 saved 26.69% on the recorded draws and 25.38% in expectation over random audits. The best common batch choice, selected in hindsight, saved 23.64% in expectation. The unrounded difference is 1.73 percentage points. Removing one study at a time shifts the estimated advantage from −2.11 to +3.23 points. The 120 starts share twelve datasets, so their variability cannot be interpreted as variation across 120 independent studies.

The audit passed in 61 of 120 runs. No unsafe releases were observed. The separate savings forecast interval covered 92 of 120 outcomes (76.67%). We missed the 30% savings and 80% forecast coverage targets. The [evaluation records](../benchmark/README.md) support recomputation of these quantities.

### A counterexample to the need for a complex predictor

On the smooth McPeak aluminum spectrum, a simple interpolator with geometric sampling saved 65.32% compared with C4's 61.68%. Both used the same ten pilot sets, tolerance and risk limit. The control used a fixed batch, a different rule for choosing points and the entire remaining set as its candidate pool. We chose it after seeing the results. It shows how far a simple alternative can go on this curve. It does not isolate which component mattered or establish performance on new studies.

Across the same twelve archives the [post-event baseline](../baseline/README.md#twelve-study-control) saved 11.24% in expectation versus 25.38% for C4. This comparison changes both the predictor and the acquisition procedure. Replacing only the batch choice within C4 with the best fixed choice gives a closer comparison at 23.64%.

Two distinct questions remain. Does the policy beat simple alternatives on unfamiliar tasks? Would skipping those particular readings save work on real instruments? One scan can return many wavelengths together. For a prospective comparison we would freeze tolerances and baselines with a lab, hide the unrequested values, compare equal-risk methods, and record setup costs, elapsed time, batches and fallback separately. A concealed full reference table would let an independent evaluator score the predictions.

## Scope and authorship

Eric led the mathematical modeling and Kathleen led the experimental evaluation. The team used ChatGPT, Codex and Claude for derivations, implementation, tests and documentation. The [later 24-study analysis](../exploratory/README.md) reused existing studies. The public release separates its arithmetic from the hackathon evaluation.

[References and study-specific tolerances](../benchmark/README.md#study-sources-and-tolerances) · [McPeak et al. data provenance](../baseline/README.md#inputs) · [Code and data terms](../NOTICE.md)
