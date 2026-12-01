import json
from pathlib import Path

import z3

answers = []
for fixture, expected in (("sat.smt2", z3.sat), ("unsat.smt2", z3.unsat)):
    solver = z3.Solver()
    solver.from_file(str(Path(__file__).with_name(fixture)))
    result = solver.check()
    if result != expected:
        raise ValueError(f"{fixture} expected {expected}, got {result}")
    answers.append(str(result))
print(json.dumps({"answers": answers}))
