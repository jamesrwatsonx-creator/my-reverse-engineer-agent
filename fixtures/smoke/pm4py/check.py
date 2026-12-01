import json
from pathlib import Path

import pandas as pd
import pm4py

events = pm4py.format_dataframe(pd.read_csv(Path(__file__).with_name("events.csv")))
edges, starts, ends = pm4py.discover_dfg(events)
if edges != {("Start", "Finish"): 2} or starts != {"Start": 2} or ends != {"Finish": 2}:
    raise ValueError("Discovery did not recover the two identical Start-to-Finish traces")
print(json.dumps({"edges": [[start, end, count] for (start, end), count in edges.items()],
                  "starts": starts, "ends": ends}))
