"""Apply the XFOIL 6.97 compatibility patch used in the original Colab run.
Run in a fresh Python process before running the solver. Optional columns are NaN.
"""
from pathlib import Path
import inspect
import re
import aerosandbox as asb

path = Path(inspect.getfile(asb.XFoil))

code = path.read_text()

# Create backup of original source file
backup = path.with_suffix(".py.bak")

if not backup.exists():
    backup.write_text(code)

# Correct XFOIL 6.97 header mismatch
marker = "# XFOIL 6.97 compatibility fix"

if marker not in code:

    pattern = r"(?m)^([ \t]*)if not len\(data\) == len\(columns\):"

    def correction(match):
        indent = match.group(1)

        lines = [
            marker,
            'if len(data) == 9 and columns == [',
            '    "alpha", "CL", "CD", "CDp", "CM",',
            '    "Chinge", "Top_Xtr", "Bot_Xtr"',
            ']:',
            '    columns = columns[:5] + ["Cpmin"] + columns[5:]',
            '',
            'if not len(data) == len(columns):'
        ]

        return "\n".join(
            indent + line if line else ""
            for line in lines
        )

    code, count = re.subn(pattern, correction, code)

    if count != 1:
        raise RuntimeError(
            "Could not locate the expected parser."
        )

# Handle optional columns absent in XFOIL 6.97
old = (
    "output = {k: np.array(v, dtype=float) "
    "for k, v in output.items()}"
)

new = (
    "output = {k: np.array(v, dtype=float) "
    "if len(v) else np.full(len(output['alpha']), np.nan) "
    "for k, v in output.items()}"
)

if old in code:
    code = code.replace(old, new, 1)
elif new not in code:
    raise RuntimeError(
        "Could not locate output conversion."
    )

# Check Python syntax before saving
compile(code, str(path), "exec")

path.write_text(code)

print("AeroSandbox successfully patched.")
print("Modified file:", path)
print("Backup saved:", backup)
