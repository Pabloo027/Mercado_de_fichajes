#!/usr/bin/env python3
"""Genera datos SINTÉTICOS con el formato de Kaggle/dcaribou, solo para probar el pipeline (make test)."""
import numpy as np, pandas as pd, os
rng = np.random.default_rng(42)
os.makedirs("data_synth", exist_ok=True)
leagues = ["GB1", "ES1", "IT1", "L1", "FR1", "NL1", "PO1"]
clubs = []
for i in range(300):
    clubs.append((i + 1, f"Club {i+1}", leagues[i % 7] if i < 210 else None))
for i in range(15): clubs.append((1000 + i, f"Club {i+1} B", None))   # filiales
pd.DataFrame(clubs, columns=["club_id", "name", "domestic_competition_id"]).to_csv("data_synth/clubs.csv", index=False)
names = {c[0]: c[1] for c in clubs}
ids = np.array([c[0] for c in clubs if c[0] < 1000 + 15 and c[0] != 0])
p = rng.pareto(1.5, len(ids)) + 1; p /= p.sum()
rows = []
for k in range(30000):
    a, b = rng.choice(ids, 2, p=p)
    d = pd.Timestamp("2012-01-01") + pd.Timedelta(days=int(rng.integers(0, 365 * 13)))
    fee = float(rng.integers(1, 80) * 1e6) if rng.random() < 0.3 else np.nan
    rows.append([k, d.date(), a, b, names[a], names[b], fee])
for k in range(200): rows.append([99000 + k, "2020-07-01", 5, 0, "Club 5", "Without Club", np.nan])
t = pd.DataFrame(rows, columns=["player_id", "transfer_date", "from_club_id", "to_club_id", "from_club_name", "to_club_name", "transfer_fee"])
t.loc[t.to_club_id == 0, "to_club_id"] = 0
t.to_csv("data_synth/transfers.csv", index=False)
print("sintético listo:", len(t), "traspasos")
