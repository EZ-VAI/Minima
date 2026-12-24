# C4 earth and environmental observations

Each query reveals one archived response at known coordinates. We selected the absolute tolerances before building the tables, independently of response distributions. They are research assumptions and have no standing as safety limits, calibration standards or user acceptance criteria.

| File | Target | Conditions | Absolute tolerance |
|---|---|---:|---:|
| `quake_accel.csv` | Mean peak horizontal acceleration by magnitude, epicentral distance and site category | 176 | 0.02 g |
| `gibraltar_pressure.csv` | Air pressure at each Gibraltar Airport observation time | 1,431 | 1 hPa |
| `norway_c14.csv` | Atmospheric Δ¹⁴C by Norwegian station and sampling period | 619 | 10‰ |

## Sources and preparation

**Earthquakes.** [Joyner and Boore's strong-motion data](https://stat.ethz.ch/R-manual/R-devel/library/nlme/html/Earthquake.html) contain 182 records from 23 earthquakes in western North America, 1940–1980. We averaged `accel` at matching Richter magnitude, epicentral distance (km) and `soil` code, excluding event and row IDs. The tolerance is 2% of gravitational acceleration. Stations observing one event may be correlated. These events, locations and targets differ from the Fiji depth archive.

**Atmospheric pressure.** We kept all 1,431 timestamps from the [Gibraltar Airport weather station](https://gt.rstudio.com/reference/gibraltar.html) in May 2023. The only predictor is minutes since midnight on May 1, computed from the archived date and time. Pressure is recorded in whole hPa. Temperature, wind and other simultaneous readings are excluded.

**Atmospheric radiocarbon.** [Nydal and Lövseth's observations](https://packages.tesselle.org/folio/reference/nydal1996.html) include 620 corrected measurements at five Norwegian stations from 1962 to 1993. See the [original report](https://doi.org/10.2172/461185). Start and end dates count days since January 1, 1962. Four indicators identify sites relative to Fruholmen. We averaged `delta` (‰) for matching sites and time intervals and excluded the measurement error `sigma`. The tolerance is one percentage point on the reference isotope-ratio scale. Sites, methods and targets differ from the Hawaiian CO₂ mole-fraction study.

Both time series allow interpolation from earlier and later observations. These results concern finite archive completion. They cannot establish future forecasting accuracy or savings in stations, samples or field trips.

## Rebuild

Run `python3 -B sources.py` here with Python 3.10+ and its standard library. The [script](sources.py) fetches missing CSV files from a [pinned Rdatasets revision](https://github.com/vincentarelbundock/Rdatasets/tree/1dcc2bf5f955cc1224a3e1307256e1fe86b68dae/csv), verifies source hashes and row counts, groups and sorts inputs, then checks the output SHA-256 values. It writes UTF-8 CSV files with LF endings and final column `y` under `holdout/`. All original observations contribute. Selection used no response labels.
