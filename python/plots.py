#!/usr/bin/env python3
"""Gráficas a partir de los TSV de results/. Uso: python python/plots.py results"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from preprocess import youth_base
import pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt

R = sys.argv[1] if len(sys.argv) > 1 else "results"
ETIQ = {"full": "grafo completo", "pre": "antes de la pandemia (2017-19)", "post": "después de la pandemia (2021-23)", "core": "solo clubes con liga", "core_grande": "solo clubes con liga, k ampliado y distancias exactas"}
def rd(n): p = f"{R}/{n}"; return pd.read_csv(p, sep="\t") if os.path.exists(p) else None

# E3: robustez
for tag in ("full", "pre", "post", "core", "core_grande"):
    r = rd(f"{tag}_robust.tsv")
    if r is None: continue
    r = r.copy(); r["scc_rel"] = r.scc_mayor / r.nodos   # SCC respecto a los clubes que QUEDAN (la fracción sobre el total es solo una recta)
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for s, g in r.groupby("estrategia"):
        m = g.groupby("k")[["scc_rel", "dist_media"]].agg(["mean", "std"]).fillna(0)
        for i, col in enumerate(["scc_rel", "dist_media"]):
            ax[i].errorbar(m.index, m[col]["mean"], yerr=m[col]["std"] if s == "aleatorio" else None, marker="o", label=s, capsize=3)
    ax[0].set_ylabel("SCC mayor / clubes que quedan"); ax[1].set_ylabel("distancia media (saltos)")
    for x in ax: x.set_xlabel("clubes eliminados (k)"); x.grid(alpha=.3)
    ax[0].legend(title="estrategia"); fig.suptitle(f"Robustez del mercado de fichajes ({ETIQ[tag]})")
    fig.tight_layout(); fig.savefig(f"{R}/fig_robust_{tag}.png", dpi=150); plt.close(fig)

# E2: antes vs después (sin igualar y con el mismo nº de traspasos)
for suf, label in (("", "sin igualar tamaños"), ("_eq", "mismo nº de traspasos")):
    a, b = rd(f"pre{suf}_summary.tsv"), rd(f"post{suf}_summary.tsv")
    if a is None or b is None: continue
    m = a.merge(b, on="metrica", suffixes=("_antes", "_despues")).set_index("metrica")
    m.columns = ["antes (2017-19)", "después (2021-23)"]
    sel = m.loc[["scc_mayor_frac", "dist_media", "diametro_cota_inf", "frac_alcanzable"]]
    ax = sel.plot.bar(figsize=(7, 4)); ax.set_xlabel("métrica"); ax.set_title(f"Antes vs después de la pandemia ({label})")
    plt.xticks(rotation=20); plt.tight_layout(); plt.savefig(f"{R}/fig_pre_post{suf}.png", dpi=150); plt.close()
    m.to_csv(f"{R}/pre_post{suf}_table.tsv", sep="\t")

# E1: ligas (cierre del ecosistema)
for tag in ("full", "pre", "post", "core"):
    l = rd(f"{tag}_league_metrics.tsv")
    if l is None: continue
    l = l.sort_values("cierre_ventas", ascending=False).head(15)
    ax = l.set_index("liga")[["cierre_ventas", "cierre_compras"]].plot.bar(figsize=(9, 4))
    ax.set_xlabel("liga"); ax.set_ylabel("fracción de traspasos que quedan dentro de la liga")
    ax.set_title(f"Cierre del ecosistema por liga ({ETIQ[tag]})")
    plt.tight_layout(); plt.savefig(f"{R}/fig_leagues_{tag}.png", dpi=150); plt.close()

# Estructura bow-tie y ranking de exportadoras / destinos
n = rd("full_scc_nodes.tsv")
if n is not None:
    ax = n["bowtie"].value_counts().plot.bar(title="Estructura bow-tie (grafo completo)"); ax.set_xlabel("región"); ax.set_ylabel("nº de clubes")
    plt.xticks(rotation=0); plt.tight_layout(); plt.savefig(f"{R}/fig_bowtie.png", dpi=150); plt.close()
    n = n[(n.traspasos_salida + n.traspasos_entrada) >= 30].copy()   # evita "canteras" con muy pocos traspasos
    n["juvenil"] = n.nombre.map(lambda x: "sí" if youth_base(x) else "no")
    cols = ["nombre", "liga", "bowtie", "juvenil", "ratio_salida", "balance", "traspasos_salida", "traspasos_entrada"]
    # canteras: proporción de traspasos que son salidas (a igualdad, más volumen primero)
    n.sort_values(["ratio_salida", "traspasos_salida"], ascending=[False, False]).head(25)[cols].round(3).to_csv(f"{R}/top_exportadoras.tsv", sep="\t", index=False)
    n.sort_values(["ratio_salida", "traspasos_entrada"], ascending=[True, False]).head(25)[cols].round(3).to_csv(f"{R}/top_destinos.tsv", sep="\t", index=False)
    # canteras entre clubes "de verdad" (con liga asignada) y mucho volumen
    cl = n[(n.liga != "OTROS") & (n.traspasos_salida + n.traspasos_entrada >= 100)]
    cl.sort_values(["ratio_salida", "traspasos_salida"], ascending=[False, False]).head(25)[cols].round(3).to_csv(f"{R}/top_exportadoras_con_liga.tsv", sep="\t", index=False)
    cl.sort_values(["ratio_salida", "traspasos_entrada"], ascending=[True, False]).head(25)[cols].round(3).to_csv(f"{R}/top_destinos_con_liga.tsv", sep="\t", index=False)
    # por volumen absoluto (balance salidas - entradas)
    n.sort_values("balance", ascending=False).head(25)[cols].round(3).to_csv(f"{R}/top_exportadoras_balance.tsv", sep="\t", index=False)
    n.sort_values("balance").head(25)[cols].round(3).to_csv(f"{R}/top_destinos_balance.tsv", sep="\t", index=False)
print("gráficas generadas en", R)
