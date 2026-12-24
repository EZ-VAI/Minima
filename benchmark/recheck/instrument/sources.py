"""Recreate the three C4 evaluation scans from independently measured files.

Run python3 -B sources.py. Add --offline to require raw files. Sample unit,
fixed absolute tolerances, provenance and limitations are documented in README.
"""

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import io
import math
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
SOURCES = {
    "selenate_xas": (
        "xraypy/xraylarch/0ff7f09a24d465a3719f6988f0c725faeefa5cab/"
        "examples/xafsdata/se_na2so4_rt.xdi",
        "6005de6a6c08db4e20a9a3c5d193209aadc13f2dbcc721e1b414bcc9e6da2e84",
        "energy_eV",
        469,
    ),
    "resonator36": (
        "scikit-rf/scikit-rf/8f2b856e90878b58c372733b71ad2e5476e61735/"
        "doc/source/examples/qfactor/data/resonator_36mm.s2p",
        "9fd37c4871cc79aa5aac9934a0c77eac739225c1e2825a393fd7603804ffd1d7",
        "frequency_Hz",
        401,
    ),
    "mcpeak_al": (
        "polyanskiy/refractiveindex.info-database/e6d15e364f70de1cad8a96a20f75689f2fba8b21/"
        "database/data/main/Al/nk/McPeak.yml",
        "4cc03719aeee3f9c9ea2ecd78affeb3212fbd19a60988d228b59d4f78245a7ec",
        "wavelength_um",
        297,
    ),
}
TOLERANCES = {"selenate_xas": 0.05, "resonator36": 1.0, "mcpeak_al": 0.20}
CSV_DIGESTS = {
    "selenate_xas": "58f12e0799f2c7f29cf32c2c9d6b99c2069c12c2f91f26befb9d64cddd35497d",
    "resonator36": "7649a8546f9b34fd2acf6d156323812f998a4e2bf060d97e3bde07249bcf6c22",
    "mcpeak_al": "a9fe574f7861b9d40f21f8fabc81cf016e8563f5fd2fc35cec107fade26e51c9",
}


def fetch(source, sha, offline):
    path = HERE / "raw" / Path(source).name
    if path.exists() or offline:
        data = path.read_bytes()
    else:
        with urlopen(
            "https://raw.githubusercontent.com/" + source, timeout=60
        ) as stream:
            data = stream.read()
    if sha256(data).hexdigest() != sha:
        raise ValueError("Raw checksum mismatch for " + source)
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(data)
    return data.decode("utf-8")


def parse(name, text):
    if name == "selenate_xas":
        if "# Sample.name: Na2SeO4" not in text or "# Column.4: itrans" not in text:
            raise ValueError("Expected transmission scan of sodium selenate")
        for line in text.splitlines():
            if line.strip() and not line.startswith("#"):
                energy, _, incident, transmitted = map(float, line.split())
                if min(incident, transmitted) <= 0:
                    raise ValueError("Nonpositive count in transmission scan")
                yield energy, math.log(incident / transmitted)
    elif name == "resonator36":
        if "# Hz S RI R 50.0" not in text or "ReS21 ImS21" not in text:
            raise ValueError("Expected two-port complex transmission")
        for line in text.splitlines():
            if line.strip() and not line.startswith(("!", "#")):
                f, _, _, real, imag, _, _, _, _ = map(float, line.split())
                yield f, 20 * math.log10(math.hypot(real, imag))
    elif name == "mcpeak_al":
        if "type: tabulated nk" not in text or "Thermally evaporated Al" not in text:
            raise ValueError("Expected optical constants of evaporated aluminium")
        for line in text.split("data: |", 1)[1].strip().splitlines():
            wavelength, _, extinction = map(float, line.split())
            yield wavelength, extinction
    else:
        raise ValueError(name)


def build(name, offline):
    source, raw_sha, axis, size = SOURCES[name]
    groups = defaultdict(list)
    for x, y in parse(name, fetch(source, raw_sha, offline)):
        if not math.isfinite(x) or not math.isfinite(y):
            raise ValueError("Nonfinite value in " + name)
        groups[x].append(y)
    if len(groups) != size or sum(map(len, groups.values())) != size:
        raise ValueError("Condition count mismatch for " + name)
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow((axis, "y"))
    for x, values in sorted(groups.items()):
        writer.writerow((format(x, ".15g"), format(mean(values), ".12g")))
    data = stream.getvalue().encode("utf-8")
    digest = sha256(data).hexdigest()
    if digest != CSV_DIGESTS[name]:
        raise ValueError("Wrong CSV checksum for " + name)
    path = HERE / "holdout" / (name + ".csv")
    path.parent.mkdir(exist_ok=True)
    if not path.exists() or path.read_bytes() != data:
        path.write_bytes(data)
    print(name, size, digest)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--offline", action="store_true")
    config = args.parse_args()
    for task in SOURCES:
        build(task, config.offline)
