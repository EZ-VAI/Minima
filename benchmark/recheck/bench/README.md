# C4 thermophysical measurements

Each query reveals the archived mean at one known thermodynamic condition. We set the absolute tolerances for this study without laboratory validation. Several temperature steps along an isochore can share one filling, and instruments can report multiple quantities together. Query savings therefore cannot be converted directly into sample preparations avoided.

| File | Selected rows → distinct conditions | Known inputs | Target | Absolute tolerance |
|---|---:|---|---|---:|
| `methane_cv.csv` | 283 → 283 | Temperature (K), pressure (MPa) | Molar heat capacity of methane at constant volume | 2.0 J/(mol·K) |
| `co2_water.csv` | 2,508 → 2,169 | Temperature (K), total pressure (MPa) | CO₂ solubility in pure water | 0.05 mol/kg of water |
| `carbonate_vle.csv` | 214 → 188 | Nominal pressure (kPa), liquid mole fractions of five species | Vapor–liquid equilibrium temperature of binary carbonate mixtures | 1.0 K |

## Sources and preparation

**Methane.** B. A. Younglove (1974), [The Specific Heats, Cσ and Cv, of Compressed and Liquefied Methane](https://doi.org/10.6028/jres.078A.023). We kept every row with that DOI in `Experimental-data/with-doi/Cv/converted_cv.csv` from the [experimental compilation](https://doi.org/10.5281/zenodo.15170798), excluding model predictions and avoiding selection by response. The abstract reports 280 state points. We retained the compilation's 283 distinct coordinates without reconciling each row against the original, so the count does not establish 283 independent experiments. The replay assumes known state coordinates, which involve equation-of-state conversions along isochores. We excluded a constant-pressure candidate because the primary source included smoothed tables.

**CO₂ in water.** A. Abd and A. Abushaikha (2026), [AquaSolDB v2.1](https://doi.org/10.5281/zenodo.23470595), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). From `solubility.csv` we selected CO₂ in salt-free water with total pressure, dropping eight rows with missing pressure. The 2,508 measured rows span 101 source IDs and several methods and instruments. We averaged repeated coordinates and withheld source, method and replicate count. When citing a value, use its `source_id` to consult the [original bibliography](https://github.com/abdul-salam94/AquaSolDB/blob/2a2baede2f5bb228d68dfcc796c29907d2b2dd8d/csv/sources.csv).

**Carbonates.** Tom Goldberg, Volker Herdegen and Andreas S. Braeuer (2026), [Isobaric Vapor-Liquid Equilibria of Binary and Multicomponent Organic Carbonate Mixtures (DMC, EMC, DEC, EC, and PC) at 101.3 kPa, 25.0, and 5.0 kPa](https://doi.org/10.1021/acs.jced.6c00429), *Journal of Chemical & Engineering Data*. The [experimental repository](https://github.com/Profbraeuer/Vapor-Liquid-equilibrium-modelling/tree/f9bea3bdce8c18fb1b07349c689212c0866e2b86) permits **research use only** and requires citation of this paper for use and redistribution. We used only the binary JSON `Experiments` section, grouped pressures at the three nominal levels, assigned liquid fractions x and 1−x to the two species and zero to the others, and averaged matching pure-component conditions at each pressure. The predictor sees no vapor composition, fitted parameters or small pressure deviations. Obtaining the assumed liquid composition may itself cost measurements in a new experiment.

## Rebuild

Run `python3 -B sources.py` here with Python 3.10+ and the standard library. Use `python3 -B sources.py --offline` with cached originals. The script uses pinned revisions, checks row counts and verifies SHA-256 for the downloads and all three output tables. The local `raw/` and `holdout/` caches stay outside the distribution.
