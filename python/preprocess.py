#!/usr/bin/env python3
"""Preprocesa transfers.csv + clubs.csv (Transfermarkt/dcaribou) -> nodes_<tag>.tsv y edges_<tag>.tsv

Grafo: nodo = club; arista dirigida A->B agregada con n_transfers y total_fee (EUR).
Ejemplo:
  python python/preprocess.py --raw data --out data/graph --tag pre  --start 2017-01-01 --end 2019-12-31
"""
import argparse, re, sys, unicodedata
import pandas as pd

NOT_CLUBS = {"without club", "retired", "career break", "unknown", "banned", "end of career", "ban", "own youth"}
# --- Detección de filiales/juveniles y fusión con el club matriz (heurística documentada) ---
ANY = re.compile(r"\b(U-?\d{2}|Yth\.?|Youth|Jgd\.?|Reserves?|Castilla|Juvenil(?:\s+[A-C])?|Primavera|Amateure|Sub-?\d+|Academy|Under[- ]?\d+)\b", re.I)
END = re.compile(r"\s+(B|C|II|III)$")
PRE = re.compile(r"^(Jong|Jeugd)\s+", re.I)
STOP = {"fc", "cf", "sl", "sc", "ac", "as", "afc", "ssc", "fk", "sk", "club", "clube", "de", "da", "do", "del", "cd", "ud", "sd", "the", "futbol", "football", "calcio"}
ALIAS = {"barca": "barcelona", "psg": "paris", "spurs": "tottenham", "man": "manchester", "utd": "united"}

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return {ALIAS.get(x, x) for x in re.findall(r"[a-z0-9]+", s) if x not in STOP}

def youth_base(name):
    """Devuelve el nombre del club matriz si 'name' parece una filial/juvenil; si no, None."""
    n = str(name); changed = False
    if PRE.search(n): n = PRE.sub("", n); changed = True
    m = ANY.search(n)
    if m: base = n[:m.start()].strip()
    else:
        m2 = END.search(n); base = n[:m2.start()].strip() if m2 else (n.strip() if changed else None)
    return base or None

def build_remap(names, clubs):
    """names: {club_id: nombre}. Solo se fusionan clubes que NO están en clubs.csv (los 'seguidos' nunca se fusionan)."""
    mv = clubs["total_market_value"].fillna(0) if "total_market_value" in clubs.columns else pd.Series(0, index=clubs.index)
    parents = [(norm(n), cid, v) for n, cid, v in zip(clubs["name"], clubs["club_id"], mv)]
    tracked = set(clubs.club_id); remap = {}
    for k, v in names.items():
        if k in tracked: continue
        b = youth_base(v)
        if not b: continue
        bt = norm(b)
        if not bt: continue
        cands = [(mv, pid) for toks, pid, mv in parents if bt <= toks and pid != k]
        if cands: remap[k] = max(cands)[1]
    return remap

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data"); ap.add_argument("--out", default="data/graph")
    ap.add_argument("--tag", default="full")
    ap.add_argument("--start", default="1900-01-01"); ap.add_argument("--end", default="2100-01-01")
    ap.add_argument("--merge-filiales", action="store_true", help="fusiona filiales/juveniles con su club matriz (heurístico)")
    ap.add_argument("--sample-transfers", type=int, default=0, help="submuestrea N traspasos (semilla fija) para igualar ventanas")
    ap.add_argument("--only-league-clubs", action="store_true", help="solo traspasos entre clubes con liga (clubs.csv)")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    t = pd.read_csv(f"{a.raw}/transfers.csv"); c = pd.read_csv(f"{a.raw}/clubs.csv")
    need = ["from_club_id", "to_club_id", "from_club_name", "to_club_name", "transfer_date", "transfer_fee"]
    miss = [x for x in need if x not in t.columns]
    if miss: sys.exit(f"Faltan columnas {miss}. Columnas reales: {t.columns.tolist()}")

    n0 = len(t)
    t["transfer_date"] = pd.to_datetime(t["transfer_date"], errors="coerce")
    t = t[(t.transfer_date >= a.start) & (t.transfer_date <= a.end)]
    n_win = len(t)
    t = t.dropna(subset=["from_club_id", "to_club_id"])
    t["from_club_id"] = t.from_club_id.astype("int64"); t["to_club_id"] = t.to_club_id.astype("int64")
    bad = t.from_club_name.str.lower().isin(NOT_CLUBS) | t.to_club_name.str.lower().isin(NOT_CLUBS)
    n_bad = int(bad.sum()); t = t[~bad]
    t["transfer_fee"] = pd.to_numeric(t.transfer_fee, errors="coerce").fillna(0).clip(lower=0)

    # nombres: clubs.csv primero, si no el más frecuente en transfers
    names = dict(zip(c.club_id, c.name))
    for idc, nmc in (("from_club_id", "from_club_name"), ("to_club_id", "to_club_name")):
        for k, v in t.groupby(idc)[nmc].agg(lambda s: s.mode().iat[0]).items(): names.setdefault(k, v)

    remap = {}
    if a.merge_filiales:
        remap = build_remap(names, c)
        t["from_club_id"] = t.from_club_id.replace(remap); t["to_club_id"] = t.to_club_id.replace(remap)

    n_self = int((t.from_club_id == t.to_club_id).sum()); t = t[t.from_club_id != t.to_club_id]
    if a.only_league_clubs:
        tr = set(c.club_id); t = t[t.from_club_id.isin(tr) & t.to_club_id.isin(tr)]
    if a.sample_transfers and len(t) > a.sample_transfers:
        t = t.sample(n=a.sample_transfers, random_state=a.seed)
    e = (t.groupby(["from_club_id", "to_club_id"]).agg(n_transfers=("transfer_fee", "size"), total_fee=("transfer_fee", "sum")).reset_index())
    ids = sorted(set(e.from_club_id) | set(e.to_club_id))
    league = dict(zip(c.club_id, c.domestic_competition_id.fillna("OTROS")))
    nodes = pd.DataFrame({"club_id": ids})
    nodes["name"] = nodes.club_id.map(lambda k: str(names.get(k, f"club_{k}")).replace("\t", " "))
    nodes["league"] = nodes.club_id.map(lambda k: league.get(k, "OTROS"))
    nodes.rename(columns={"club_id": "id_club", "name": "nombre", "league": "liga"}).to_csv(f"{a.out}_nodes_{a.tag}.tsv", sep="\t", index=False)
    e.astype({"total_fee": "int64"}).rename(columns={"from_club_id": "origen", "to_club_id": "destino", "n_transfers": "n_traspasos", "total_fee": "coste_total"}).to_csv(f"{a.out}_edges_{a.tag}.tsv", sep="\t", index=False)
    print(f"[{a.tag}] filas={n0} en_ventana={n_win} descartadas_no_club={n_bad} autobucles={n_self} fusionados={len(remap)} "
          f"-> nodos={len(nodes)} aristas={len(e)} (sin liga: {(nodes.league=='OTROS').sum()})")

if __name__ == "__main__":
    main()
