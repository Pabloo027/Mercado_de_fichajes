#!/usr/bin/env python3
"""E2 ampliado: serie temporal de conectividad con ventanas móviles de 3 años y el MISMO nº de traspasos por ventana.
Sirve para distinguir un cambio por la pandemia de una tendencia previa.
Uso: python python/serie_anual.py --raw data --out results --n 9000 --semillas 5 [--merge-filiales] [--solo-liga --n 0 --etiqueta core]
--n 0 => usa como n el tamaño de la ventana más pequeña (redondeado a centenas)."""
import argparse, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preprocess import NOT_CLUBS, build_remap
import pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt

ap = argparse.ArgumentParser()
ap.add_argument("--raw", default="data"); ap.add_argument("--out", default="results")
ap.add_argument("--n", type=int, default=9000); ap.add_argument("--semillas", type=int, default=5)
ap.add_argument("--desde", type=int, default=2011); ap.add_argument("--hasta", type=int, default=2023)
ap.add_argument("--merge-filiales", action="store_true"); ap.add_argument("--bin", default="bin/grafos")
ap.add_argument("--solo-liga", action="store_true", help="solo traspasos entre clubes con liga (clubs.csv)")
ap.add_argument("--etiqueta", default="", help="sufijo de los ficheros de salida")
a, _ = ap.parse_known_args()

t = pd.read_csv(f"{a.raw}/transfers.csv"); c = pd.read_csv(f"{a.raw}/clubs.csv")
t["transfer_date"] = pd.to_datetime(t["transfer_date"], errors="coerce")
t = t.dropna(subset=["from_club_id", "to_club_id", "transfer_date"])
t["from_club_id"] = t.from_club_id.astype("int64"); t["to_club_id"] = t.to_club_id.astype("int64")
t = t[~(t.from_club_name.str.lower().isin(NOT_CLUBS) | t.to_club_name.str.lower().isin(NOT_CLUBS))]
t["transfer_fee"] = pd.to_numeric(t.transfer_fee, errors="coerce").fillna(0).clip(lower=0)
names = dict(zip(c.club_id, c.name))
for idc, nmc in (("from_club_id", "from_club_name"), ("to_club_id", "to_club_name")):
    for k, v in t.groupby(idc)[nmc].agg(lambda s: s.mode().iat[0]).items(): names.setdefault(k, v)
if a.merge_filiales:
    remap = build_remap(names, c)
    t["from_club_id"] = t.from_club_id.replace(remap); t["to_club_id"] = t.to_club_id.replace(remap)
t = t[t.from_club_id != t.to_club_id]
league = dict(zip(c.club_id, c.domestic_competition_id.fillna("OTROS")))
if a.solo_liga:
    tr = set(c.club_id); t = t[t.from_club_id.isin(tr) & t.to_club_id.isin(tr)]
if a.n == 0:
    tam = [len(t[(t.transfer_date >= f"{y}-01-01") & (t.transfer_date <= f"{y+2}-12-31")]) for y in range(a.desde, a.hasta + 1)]
    a.n = int(min(tam) // 100 * 100); print(f"[serie] n automático = {a.n} traspasos por ventana (ventana más pequeña: {min(tam)})")
sfx = f"_{a.etiqueta}" if a.etiqueta else ""

rows = []; tmp = tempfile.mkdtemp()
for y in range(a.desde, a.hasta + 1):
    w = t[(t.transfer_date >= f"{y}-01-01") & (t.transfer_date <= f"{y+2}-12-31")]
    if len(w) < a.n:
        print(f"[aviso] ventana {y}-{y+2}: solo {len(w)} traspasos limpios (< {a.n}); se omite"); continue
    for s in range(1, a.semillas + 1):
        e = w.sample(n=a.n, random_state=s).groupby(["from_club_id", "to_club_id"]).agg(
            n_traspasos=("transfer_fee", "size"), coste_total=("transfer_fee", "sum")).reset_index()
        ids = sorted(set(e.from_club_id) | set(e.to_club_id))
        nd = pd.DataFrame({"id_club": ids}); nd["nombre"] = nd.id_club.map(lambda k: str(names.get(k, f"club_{k}")).replace("\t", " ")); nd["liga"] = nd.id_club.map(lambda k: league.get(k, "OTROS"))
        nd.to_csv(f"{tmp}/n.tsv", sep="\t", index=False)
        e.rename(columns={"from_club_id": "origen", "to_club_id": "destino"}).astype({"coste_total": "int64"}).to_csv(f"{tmp}/e.tsv", sep="\t", index=False)
        subprocess.run([a.bin, "analyze", "--nodes", f"{tmp}/n.tsv", "--edges", f"{tmp}/e.tsv", "--out", f"{tmp}/o", "--samples", "300", "--seed", "1"], check=True, capture_output=True)
        m = pd.read_csv(f"{tmp}/o_summary.tsv", sep="\t").set_index("metrica").valor
        rows.append(dict(anio_inicio=y, ventana=f"{y}-{str(y+2)[2:]}", semilla=s, nodos=m.nodos, aristas=m.aristas, scc_mayor=m.scc_mayor,
                         scc_mayor_frac=m.scc_mayor_frac, dist_media=m.dist_media, frac_alcanzable=m.frac_alcanzable, aristas_por_nodo=m.aristas / m.nodos))
    print(f"[serie] ventana {y}-{y+2} lista")
d = pd.DataFrame(rows); d.to_csv(f"{a.out}/serie_anual{sfx}.tsv", sep="\t", index=False)
cols = ["nodos", "aristas", "scc_mayor", "scc_mayor_frac", "dist_media", "frac_alcanzable", "aristas_por_nodo"]
g = d.groupby(["anio_inicio", "ventana"])[cols].agg(["mean", "std"]).round(4); g.to_csv(f"{a.out}/serie_anual_resumen{sfx}.tsv", sep="\t")
print(g.xs("mean", axis=1, level=1).to_string())

x = d.groupby("anio_inicio").mean(numeric_only=True); sd = d.groupby("anio_inicio").std(numeric_only=True).fillna(0)
fig, ax = plt.subplots(1, 3, figsize=(14, 4))
for i, (col, lab) in enumerate([("scc_mayor_frac", "fracción de clubes en la SCC mayor"), ("dist_media", "distancia media (saltos)"), ("aristas_por_nodo", "aristas por nodo (concentración)")]):
    ax[i].errorbar(x.index, x[col], yerr=sd[col], marker="o", capsize=3); ax[i].set_ylabel(lab); ax[i].set_xlabel("primer año de la ventana de 3 años"); ax[i].grid(alpha=.3)
    ax[i].axvspan(2018, 2020, color="red", alpha=.12)   # ventanas que incluyen 2020
ax[0].set_title(f"Serie temporal con {a.n} traspasos por ventana{' (solo clubes con liga)' if a.solo_liga else ''} (zona roja: ventanas que incluyen 2020)", loc="left", fontsize=10)
fig.tight_layout(); fig.savefig(f"{a.out}/fig_serie_anual{sfx}.png", dpi=150)

# Control "placebo": cambio previo (2013-15 -> 2017-19) frente al cambio que cruza la pandemia (2017-19 -> 2021-23)
if all(y in x.index for y in (2013, 2017, 2021)):
    pl = pd.DataFrame({"cambio_previo_2013_a_2017": x.loc[2017] - x.loc[2013], "cambio_pandemia_2017_a_2021": x.loc[2021] - x.loc[2017]}).loc[cols]
    pl["razon_pandemia_sobre_previo"] = (pl.cambio_pandemia_2017_a_2021 / pl.cambio_previo_2013_a_2017).round(2)
    pl.round(4).to_csv(f"{a.out}/serie_anual_placebo{sfx}.tsv", sep="\t"); print(pl.round(4).to_string())
