
import json
import sys
import numpy as np
import pandas as pd
import aerosandbox as asb
import matplotlib.pyplot as plt

from pathlib import Path
from airfoil_project import naca4412, cst_coords

OUT = Path("verification")
OUT.mkdir(exist_ok=True)

XFOIL = "/usr/local/bin/xfoil"

# Load existing optimized geometry
with open("results/optimized.json") as f:
    saved = json.load(f)

geometries = {
    "NACA4412": naca4412(),
    "PSO": cst_coords(np.array(saved["CST"]))
}


def evaluate(name, re, alpha, max_iter=150,
             panels=279, sequence=None, ncrit=9):

    row = {
        "airfoil": name,
        "Re": re,
        "alpha": float(alpha),
        "max_iter": max_iter,
        "panels": panels,
        "Ncrit": ncrit,
        "status": "failed",
        "CL": np.nan,
        "CD": np.nan,
        "CM": np.nan,
        "LD": np.nan,
        "Top_Xtr": np.nan,
        "Bot_Xtr": np.nan
    }

    try:
        foil = asb.Airfoil(
            name=name,
            coordinates=geometries[name]
        )

        solver = asb.XFoil(
            airfoil=foil,
            Re=float(re),
            mach=0.0,
            n_crit=ncrit,
            xtr_upper=0.3,
            xtr_lower=0.6,
            max_iter=max_iter,
            hinge_point_x=0.75,
            xfoil_command=XFOIL,
            xfoil_repanel=True,
            xfoil_repanel_n_points=panels,
            timeout=120
        )

        if sequence is None:
            result = solver.alpha(float(alpha))
        else:
            result = solver.alpha(
                np.array(sequence),
                start_at=None
            )

        angles = np.asarray(
            result["alpha"]
        ).reshape(-1)

        indices = np.flatnonzero(
            np.isclose(angles, alpha, atol=0.001)
        )

        if len(indices) == 0:
            return row

        j = indices[0]

        for key in ["CL", "CD", "CM",
                    "Top_Xtr", "Bot_Xtr"]:

            if key in result:
                values = np.asarray(
                    result[key]
                ).reshape(-1)

                if j < len(values):
                    row[key] = float(values[j])

        if (
            np.all(np.isfinite([
                row["CL"], row["CD"], row["CM"]
            ]))
            and row["CD"] > 0
        ):
            row["LD"] = row["CL"] / row["CD"]
            row["status"] = "converged"

    except Exception as e:
        print("XFOIL error:", name, re, alpha, str(e))

    return row


def retry_failed():

    rows = []

    for alpha in [0, 10]:

        # Method 1: Increase iteration limit
        r = evaluate(
            "NACA4412", 1000000, alpha,
            max_iter=300
        )
        r["method"] = "300_iterations"
        rows.append(r)

        # Method 2: Approach target gradually
        sequence = np.arange(
            alpha - 2,
            alpha + 0.01,
            0.25
        )

        r = evaluate(
            "NACA4412", 1000000, alpha,
            max_iter=300,
            sequence=sequence
        )
        r["method"] = "alpha_continuation"
        rows.append(r)

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "retry_failed.csv", index=False)
    print(df.to_string(index=False))


def fine_sweep():

    ranges = {
        500000: (5.5, 7.5),
        1000000: (4.5, 6.5),
        2000000: (4.5, 6.5),
        3000000: (3.5, 5.5)
    }

    rows = []

    for re, (start, end) in ranges.items():

        for name in geometries:

            for alpha in np.arange(
                start, end + 0.01, 0.25
            ):
                r = evaluate(name, re, alpha)
                rows.append(r)

                print(
                    name, re, alpha,
                    r["status"], r["LD"]
                )

    df = pd.DataFrame(rows)

    df.to_csv(
        OUT / "fine_alpha_sweep.csv",
        index=False
    )

    for coefficient in [
        "CL", "CD", "CM", "LD",
        "Top_Xtr", "Bot_Xtr"
    ]:

        fig, axes = plt.subplots(
            2, 2, figsize=(11, 8)
        )

        for ax, re in zip(
            axes.flat, ranges.keys()
        ):

            for name in geometries:

                data = df[
                    (df["Re"] == re)
                    & (df["airfoil"] == name)
                ]

                ax.plot(
                    data["alpha"],
                    data[coefficient],
                    "o-", label=name
                )

            ax.set_title(f"Re = {re:,}")
            ax.set_xlabel("Alpha (deg)")
            ax.set_ylabel(coefficient)
            ax.grid(alpha=0.3)
            ax.legend()

        fig.tight_layout()

        fig.savefig(
            OUT / f"fine_{coefficient}.png",
            dpi=200
        )

        plt.close(fig)


def panel_study():

    rows = []

    for name in geometries:

        for alpha in [4, 5, 6]:

            for panels in [160, 220, 279]:

                r = evaluate(
                    name, 1000000, alpha,
                    panels=panels
                )

                rows.append(r)

                print(
                    name, alpha, panels,
                    r["status"], r["LD"]
                )

    df = pd.DataFrame(rows)

    df.to_csv(
        OUT / "panel_study.csv",
        index=False
    )


if __name__ == "__main__":

    task = sys.argv[1]

    if task == "retry":
        retry_failed()

    elif task == "fine":
        fine_sweep()

    elif task == "panels":
        panel_study()

    else:
        raise ValueError("Unknown verification task")
