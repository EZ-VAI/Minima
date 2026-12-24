# C4 materials and energy experiments

These replays hide the responses of three independent studies while supplying the experimental coordinates. Each query reveals one archived reading per distinct condition. We chose absolute tolerances in physical units before running the solver. They are screening assumptions, separate from reported uncertainties and engineering acceptance criteria.

| File | Maximum queries | Absolute tolerance | Known inputs |
|---|---:|---:|---|
| `turning_ra.csv` | 180 | 0.1 μm | Cutting speed (m/min), feed (mm/rev), cut depth and shaft diameter (mm), tool state, axial position |
| `dilution.csv` | 270 | 0.005 kJ/mol | Solute, KCl molality in solvent, initial and final solute molalities (mol/kg) |
| `magnet_3e6.csv` | 503 | 20 kW/m³ | Frequency (Hz), flux density amplitude (T), temperature (°C) |

## Surface roughness after turning

The [AISI 12L14 study](https://doi.org/10.5281/zenodo.18815900) used a crossed design. We withheld profilometer roughness Ra from the [original records](https://github.com/Matheuscp98/AISI12L14/blob/34a7fe3ce83eae0925cca33b854b765d161ded63/data.csv). The authors' outer array defines new and worn tools with nominal wear of 0 and 0.30 mm. The archive does not specify when wear was verified. We assume the category is known and make no prediction of future wear. Two indicators distinguish the middle and live-center end from the chuck end.

We averaged all radial positions and replicates sharing the six input factors, reducing 2,448 observations to 180 conditions. We dropped record IDs, replicate IDs and other responses. Several readings may share one workpiece, so queries avoided cannot be converted to shafts saved.

## Enthalpy of dilution

Wang, Xu, Lin and Sun, *Thermochimica Acta* 425 (2005), 31–37. The first three complete groups in the [NIST/TRC record](https://github.com/usnistgov/thermoML/blob/bfbc03ed7c9dfa144d11bc4925eca5ccf4723cfd/ThermoML%20example%20files/legacy%20format/prior%20names/2005wanxu3.xml) share a solvent system at 298.15 K and 101.3 kPa. Liquid calorimetry produced 90 readings each for glycine, L-alanine and L-serine. Two indicators encode the latter two relative to glycine. We excluded three variable-temperature pure-water groups with different inputs, plus fitted coefficients, uncertainties and other responses. The query budget omits solution preparation and changeover time.

## Magnetic core loss per unit volume

We selected all zero-DC-bias sinusoidal records from [Princeton MagNet 3E6](https://github.com/PrincetonUniversity/magnet/blob/8a6892e91ac622e42f8b9182a6dfe9094ceea97a/src/magnet/data/3E6_database.h5). Following the [authors' interface](https://github.com/PrincetonUniversity/magnet/blob/8a6892e91ac622e42f8b9182a6dfe9094ceea97a/app/ui_db.py), both duty-cycle fields must equal −1. We divided loss in W/m³ by 1,000 to obtain kW/m³. Frequency and flux density come from the measured waveform and can differ from device settings. The replay assumes these coordinates are known. Fewer loss queries do not establish fewer waveform acquisitions. See [Serrano et al.](https://doi.org/10.1109/TPEL.2023.3291084) and [Li et al.](https://doi.org/10.1109/TPEL.2023.3309232) for measurement and processing details.

## Rebuild

Use Python 3.10+ and h5py. The original checks used Python 3.12 and h5py 3.11.0. Run `python3 -B sources.py` here, or `python3 -B sources.py --offline` with originals in `raw/`. The script verifies pinned source hashes and row counts, sorts inputs and prints output SHA-256 values for comparison below. Only the turning study has repeated coordinates. Original and derived tables stay local.

| File | SHA-256 |
|---|---|
| turning_ra.csv | `8db283dd7bcba65329782cf1e8b608864d5b1fbd9c5eaf419f0bba20d6f7b6c8` |
| dilution.csv | `de1c035ad06731a4eb609735ca959c993a0130c53dcb4631ff8733d231d60d59` |
| magnet_3e6.csv | `03af7beefa8765bd517e55bb24d3bcb1a4bcd1c60cbb77eac6f9aac684e62b6f` |
