"""Retry the documented missing refined point; execute via xvfb-run."""
import numpy as np
import pandas as pd
from numerical_verification import evaluate

result = evaluate(
    "PSO",
    3000000,
    4.25,
    max_iter=300,
    sequence=np.arange(3.5, 4.26, 0.125)
)

print(pd.DataFrame([result]).to_string(index=False))

pd.DataFrame([result]).to_csv(
    "verification/fine_retry.csv",
    index=False
)
