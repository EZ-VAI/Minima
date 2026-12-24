# Code, data and attribution

The [MIT License](LICENSE) applies to the team's original software and accompanying documentation. It does not change third-party terms, grant rights to third-party datasets or cover the linked videos. The package contains no API credentials or connection to a hosted model.

## Included inputs

- [Aluminum spectrum](baseline/mcpeak_al.csv) from McPeak et al., *Plasmonic Films Can Easily Be Better*, ACS Photonics (2015), [DOI](https://doi.org/10.1021/ph5004237). The [refractiveindex.info record](https://github.com/polyanskiy/refractiveindex.info-database/blob/e6d15e364f70de1cad8a96a20f75689f2fba8b21/database/data/main/Al/nk/McPeak.yml) is supplied under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). We extracted wavelength and extinction coefficient and sorted the rows by wavelength.
- The pilot indices, [evaluation receipts](benchmark/receipts.csv), [study chart](docs/results.svg) and [exploratory summaries](exploratory/starts.csv) are records of the team's computations. They contain no raw response tables.
- [Development statistics](c4/README.md#release-scope) are team-generated model features, error counts and fitted estimates for 552 runs on 46 development studies. Each record carries a study identifier. The release uses these as fixed training inputs. It does not redistribute the source tables behind them or rebuild those summaries from scratch.

## Optional external data

The [study register](benchmark/README.md#study-sources-and-tolerances) gives attribution, tolerances and upstream sources. See also the detailed notes for [materials](benchmark/recheck/material/README.md), [thermophysical data](benchmark/recheck/bench/README.md), [field observations](benchmark/recheck/field/README.md) and [instrument scans](benchmark/recheck/instrument/README.md). Data preparation scripts fetch external material only when invoked. Keep those files in local caches and comply with the applicable terms.

In particular, the [carbonate data](https://github.com/Profbraeuer/Vapor-Liquid-equilibrium-modelling/tree/f9bea3bdce8c18fb1b07349c689212c0866e2b86) are for scientific research and require citation of [Goldberg, Herdegen and Braeuer (2026)](https://doi.org/10.1021/acs.jced.6c00429). AquaSolDB v2.1 by [Abd and Abushaikha](https://doi.org/10.5281/zenodo.23470595) is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The local preparation scripts filter and group observations as specified in the study notes.

The code imports NumPy, SciPy, scikit-learn, joblib and threadpoolctl through the Python environment. The optional material loader also uses h5py. Their separate distributions retain their own licenses.
