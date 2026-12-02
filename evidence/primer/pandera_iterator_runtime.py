import json
from pathlib import Path
import sys

import pandas as pd


state = Path(__file__).resolve().parent
frame = pd.DataFrame({1: [10], 2: [20]})
labels = list(frame)
assert labels == [1, 2]
try:
    [row[0] for row in frame]
except TypeError as error:
    row_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Integer column labels unexpectedly behaved as row sequences")
try:
    pd.DataFrame.from_records(data=frame)
except TypeError as error:
    frame_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("This pandas version unexpectedly accepted a DataFrame in from_records")
valid = pd.DataFrame.from_records(data=[[1, 2], [3, 4]])
assert valid.values.tolist() == [[1, 2], [3, 4]]
output = {
    "python": sys.version,
    "pandas_version": pd.__version__,
    "column_labels": labels,
    "treating_labels_as_rows": row_error,
    "from_records_dataframe": frame_error,
    "from_records_sequences": valid.values.tolist(),
    "limitations": [
        "Pandas 3.1.1 comes from the separate pandas-stubs primer venv; the Pandera primer venv contains stubs but no pandas runtime.",
        "This is a runtime control of pandas, not an execution of Pandera or its tests; the version may differ from supported Pandera installations.",
        "The static verdict concerns only the changed nested iterator explanation, not whether the original from_records warning is correct across pandas versions.",
    ],
}
(state / "pandera-iterator-runtime.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
print("Pandas 3.1.1 iterates over integer labels, rejects a DataFrame in from_records, and accepts row sequences.")
