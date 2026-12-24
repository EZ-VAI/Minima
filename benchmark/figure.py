"""Render the README chart from the scored receipts. Python standard library."""

from pathlib import Path
from html import escape
import reproduce

OUTPUT = Path(__file__).resolve().parents[1] / "docs/results.svg"
LABELS = {
    "mcpeak_al": "Aluminum film",
    "selenate_xas": "Selenate spectrum",
    "dilution": "Enthalpy of dilution",
    "gibraltar_pressure": "Gibraltar air pressure",
    "methane_cv": "Methane heat capacity",
    "resonator36": "Resonator response",
    "magnet_3e6": "Magnetic core loss",
    "turning_ra": "Surface roughness",
    "co2_water": "CO₂ solubility",
    "carbonate_vle": "Carbonate mixtures",
    "quake_accel": "Ground acceleration",
    "norway_c14": "Radiocarbon",
}


def render():
    studies, totals = reproduce.summary()
    rows = sorted(studies, key=lambda name: -studies[name]["observed"])
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 565" role="img" aria-labelledby="t d">',
        '<title id="t">Readings saved in 12 archived studies</title>',
        '<desc id="d">Ten starts per study. Equal-study mean 26.69 percent. Five studies saved no readings.</desc>',
        '<rect width="960" height="565" fill="#f8faf9" rx="12"/>',
        '<g font-family="Arial, Helvetica, sans-serif" fill="#122e33">',
    ]

    def label(x, y, value, size=17, color="#122e33", weight=400, anchor="start"):
        out.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}"'
            f' fill="{color}" text-anchor="{anchor}">{escape(value)}</text>'
        )

    label(30, 42, "Readings saved by study", 26, weight=700)
    label(
        30,
        70,
        "C4   /   10 starts per study   /   All pilot, follow-up and audit readings counted",
        16,
        "#415a5e",
    )
    label(926, 43, f'{float(totals["observed"]):.2%}', 32, "#00665e", 700, "end")
    label(926, 70, "equal-study mean", 16, "#415a5e", anchor="end")
    for x, name in [(30, "STUDY"), (249, "SETTINGS"), (927, "SAVED")]:
        label(x, 111, name, 13, "#455c61", 700, "start" if x == 30 else "end")
    for n in range(0, 61, 20):
        x = 282 + n * 8
        label(x, 111, f"{n}%", 14, "#455c61", anchor="middle")
        out.append(f'<path d="M{x} 124V538" stroke="#d4dfdc"/>')
    for i, key in enumerate(rows):
        rate = float(studies[key]["observed"])
        y = 143 + i * 34
        label(30, y + 6, LABELS[key])
        label(249, y + 6, f"{reproduce.STUDIES[key]:,}", 16, "#455c61", anchor="end")
        if rate:
            out.append(
                f'<rect x="282" y="{y-8}" width="{800*rate:.2f}" height="16" rx="3" fill="#08786c"/>'
            )
        else:
            out.append(f'<circle cx="282" cy="{y}" r="4" fill="#829897"/>')
        label(
            927, y + 6, f"{rate:.2%}", 17, "#095c55" if rate else "#556d71", 700, "end"
        )
    out.append("</g></svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    OUTPUT.write_text(render(), encoding="utf-8")
