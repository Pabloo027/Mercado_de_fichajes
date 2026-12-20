#!/usr/bin/env python3
"""Resume E2 repetido con varias semillas de submuestreo. Uso: python e2_semillas.py results/semillas results"""
import sys, glob, re
import pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt

D, R = sys.argv[1], sys.argv[2]
rows = []
for f in sorted(glob.glob(f"{D}/s*_pre_summary.tsv")):
    s = re.search(r"/s(\d+)_pre_summary", f).group(1)
    a = pd.read_csv(f, sep="\t").set_index("metrica").valor
    b = pd.read_csv(f.replace("_pre_", "_post_"), sep="\t").set_index("metrica").valor
    for k in a.index: rows.append((int(s), k, a[k], b[k]))
d = pd.DataFrame(rows, columns=["semilla", "metrica", "antes", "despues"])
d["dif"] = d.despues - d.antes
sel = ["nodos", "aristas", "scc_mayor", "scc_mayor_frac", "dist_media", "diametro_cota_inf", "frac_alcanzable", "bowtie_entrada", "bowtie_salida"]
g = d[d.metrica.isin(sel)].groupby("metrica")
out = pd.DataFrame({"antes_media": g.antes.mean(), "antes_desv": g.antes.std(), "despues_media": g.despues.mean(), "despues_desv": g.despues.std(),
                    "dif_media": g.dif.mean(), "dif_desv": g.dif.std(), "semillas_con_despues_mayor": g.dif.apply(lambda x: int((x > 0).sum())), "n_semillas": g.dif.size()}).loc[sel].round(4)
out.to_csv(f"{R}/e2_semillas_resumen.tsv", sep="\t")
print(out.to_string())
ax = out.loc[["scc_mayor_frac", "frac_alcanzable"]][["antes_media", "despues_media"]].plot.bar(
    yerr=[out.loc[["scc_mayor_frac", "frac_alcanzable"], "antes_desv"].values, out.loc[["scc_mayor_frac", "frac_alcanzable"], "despues_desv"].values], capsize=4, figsize=(6, 4))
ax.set_ylabel("valor (media ± desv. típica)"); ax.set_title(f"E2 con {int(out.n_semillas.iloc[0])} semillas de submuestreo"); ax.legend(["antes (2017-19)", "después (2021-23)"])
plt.xticks(rotation=0); plt.tight_layout(); plt.savefig(f"{R}/fig_e2_semillas.png", dpi=150)
