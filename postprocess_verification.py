"""Regenerate repeatability and equal-lift summaries in a run directory.
Execute from the directory containing results/ and verification/.
"""
import matplotlib
matplotlib.use("Agg")
from pathlib import Path
Path("verification").mkdir(exist_ok=True)

import json
import pandas as pd
import numpy as np

paths = {
    42: "results/optimized.json",
    43: "verification/seed43/optimized.json",
    44: "verification/seed44/optimized.json"
}

rows = []

for seed, path in paths.items():

    with open(path) as f:
        data = json.load(f)

    aero = data["aero"]
    geo = data["geometry"]

    rows.append({
        "Seed": seed,
        "CL": aero["CL"],
        "CD": aero["CD"],
        "CM": aero["CM"],
        "LD": aero["LD"],
        "LD_gain_percent":
            100 * (aero["LD"]/json.loads(Path("results/baseline_aero.json").read_text())["raw"]["LD"] - 1),
        "Thickness_percent":
            geo["max_thickness"] * 100,
        "Camber_percent":
            geo["max_camber"] * 100,
        "Valid_geometry": geo["valid"]
    })

repeatability = pd.DataFrame(rows)

print(repeatability.to_string(index=False))

print("Mean L/D:", repeatability["LD"].mean())

print("Sample standard deviation:",
      repeatability["LD"].std(ddof=1))

print("Coefficient of variation (%):",
      100 * repeatability["LD"].std(ddof=1)
      / repeatability["LD"].mean())

repeatability.to_csv(
    "verification/pso_repeatability.csv",
    index=False
)

import matplotlib.pyplot as plt

plt.figure(figsize=(9, 5))

for seed, folder in {
    42: "results",
    43: "verification/seed43",
    44: "verification/seed44"
}.items():

    h = pd.read_csv(f"{folder}/history.csv")

    plt.plot(
        h["evaluations"],
        h["LD"],
        label=f"Seed {seed}"
    )

plt.axhline(
    123,
    linestyle="--",
    label="Published benchmark"
)

plt.xlabel("Candidate evaluations")
plt.ylabel("Lift-to-drag ratio")
plt.title("PSO Repeatability Study")
plt.grid(alpha=0.3)
plt.legend()
plt.tight_layout()

plt.savefig(
    "verification/pso_repeatability.png",
    dpi=300
)

plt.close()

import pandas as pd
import numpy as np

df = pd.read_csv("results/off_design.csv")

target_CL = 1.0
rows = []

for (re, name), group in df.groupby(
    ["Re", "airfoil"]
):

    group = group.sort_values("alpha")

    for i in range(len(group) - 1):

        a = group.iloc[i]
        b = group.iloc[i+1]

        if (
            a["status"] == "converged"
            and b["status"] == "converged"
            and np.isclose(
                b["alpha"] - a["alpha"], 1.0
            )
            and a["CL"] <= target_CL <= b["CL"]
            and b["CL"] > a["CL"]
        ):

            fraction = (
                (target_CL - a["CL"])
                / (b["CL"] - a["CL"])
            )

            alpha = a["alpha"] + fraction * (
                b["alpha"] - a["alpha"]
            )

            cd = a["CD"] + fraction * (
                b["CD"] - a["CD"]
            )

            cm = a["CM"] + fraction * (
                b["CM"] - a["CM"]
            )

            rows.append({
                "Re": re,
                "airfoil": name,
                "CL": target_CL,
                "alpha": alpha,
                "CD": cd,
                "CM": cm,
                "LD": target_CL/cd
            })

            break

equal_lift = pd.DataFrame(rows)

print(equal_lift.to_string(index=False))

equal_lift.to_csv(
    "verification/equal_lift_comparison.csv",
    index=False
)

