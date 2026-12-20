// main.cpp - Mercado de fichajes como grafo dirigido de clubes
// Uso:
//   grafos analyze --nodes N.tsv --edges E.tsv --out results/full [--samples 200] [--seed 1]
//   grafos path    --nodes N.tsv --edges E.tsv --out results/full --pairs data/pairs.tsv
//   grafos robust  --nodes N.tsv --edges E.tsv --out results/full [--ks 0,5,10,20,40] [--reps 20] [--seed 1] [--samples 100]
#include "grafo.hpp"
#include <set>
using namespace std;

static map<string, string> parseArgs(int argc, char** argv) {
    map<string, string> a;
    for (int i = 2; i + 1 < argc; i += 2) a[argv[i]] = argv[i + 1];
    return a;
}
static string get(map<string, string>& a, const string& k, const string& def = "") { return a.count(k) ? a[k] : def; }

struct Stats { vector<long long> outN, inN; vector<double> outFee, inFee; };
static Stats nodeStats(const Graph& g) {
    Stats s; s.outN.assign(g.N, 0); s.inN.assign(g.N, 0); s.outFee.assign(g.N, 0); s.inFee.assign(g.N, 0);
    for (int u = 0; u < g.N; u++) for (auto& e : g.out[u]) { s.outN[u] += e.n; s.inN[e.to] += e.n; s.outFee[u] += e.fee; s.inFee[e.to] += e.fee; }
    return s;
}

// ---------------------------------------------------------------- analyze
static int cmdAnalyze(const Graph& g, map<string, string>& a) {
    string out = get(a, "--out", "results/full");
    int samples = stoi(get(a, "--samples", "200")); unsigned seed = stoul(get(a, "--seed", "1"));
    vector<char> alive(g.N, 1);
    SCC s = kosaraju(g, alive); Metrics m = computeMetrics(g, alive, samples, seed);
    Stats st = nodeStats(g);

    // Bow-tie: CORE = mayor SCC; IN = llega al core; OUT = alcanzable desde el core
    vector<int> core; for (int u = 0; u < g.N; u++) if (s.comp[u] == s.largest) core.push_back(u);
    auto toCore = reachFrom(g, core, false), fromCore = reachFrom(g, core, true);
    // Rol en la condensación (DAG de componentes): SOURCE / SINK / MID / ISOLATED
    vector<char> hasIn(s.ncomp, 0), hasOut(s.ncomp, 0);
    for (int u = 0; u < g.N; u++) for (auto& e : g.out[u]) if (s.comp[u] != s.comp[e.to]) { hasOut[s.comp[u]] = 1; hasIn[s.comp[e.to]] = 1; }
    int nSrc = 0, nSnk = 0, nIso = 0;
    for (int c = 0; c < s.ncomp; c++) { if (!hasIn[c] && !hasOut[c]) nIso++; else if (!hasIn[c]) nSrc++; else if (!hasOut[c]) nSnk++; }

    int nIn = 0, nOut = 0, nOther = 0;
    ofstream fn(out + "_scc_nodes.tsv");
    fn << "id_club\tnombre\tliga\tcomp\ttam_comp\tbowtie\trol_dag\ttraspasos_salida\ttraspasos_entrada\tcoste_salida\tcoste_entrada\tbalance\tratio_salida\n";
    for (int u = 0; u < g.N; u++) {
        int c = s.comp[u]; string bt;
        if (c == s.largest) bt = "NUCLEO"; else if (toCore[u]) { bt = "ENTRADA"; nIn++; } else if (fromCore[u]) { bt = "SALIDA"; nOut++; } else { bt = "RESTO"; nOther++; }
        string role = (!hasIn[c] && !hasOut[c]) ? "AISLADO" : !hasIn[c] ? "FUENTE" : !hasOut[c] ? "SUMIDERO" : "INTERMEDIO";
        fn << g.id[u] << '\t' << g.name[u] << '\t' << g.league[u] << '\t' << c << '\t' << s.size[c] << '\t' << bt << '\t' << role << '\t'
           << st.outN[u] << '\t' << st.inN[u] << '\t' << (long long)st.outFee[u] << '\t' << (long long)st.inFee[u] << '\t' << st.outN[u] - st.inN[u] << '\t' << ((st.outN[u] + st.inN[u]) ? (double)st.outN[u] / (st.outN[u] + st.inN[u]) : 0.0) << '\n';
    }
    ofstream fs(out + "_summary.tsv"); fs << "metrica\tvalor\n";
    fs << "nodos\t" << m.nodes << "\naristas\t" << m.edges << "\nn_scc\t" << m.nscc << "\nscc_mayor\t" << m.largest
       << "\nscc_mayor_frac\t" << (double)m.largest / m.nodes << "\nbowtie_entrada\t" << nIn << "\nbowtie_salida\t" << nOut << "\nbowtie_resto\t" << nOther
       << "\ndag_fuentes\t" << nSrc << "\ndag_sumideros\t" << nSnk << "\ndag_aislados\t" << nIso
       << "\ndist_media\t" << m.avgDist << "\ndiametro_cota_inf\t" << m.diam << "\nfrac_alcanzable\t" << m.reachFrac << "\n";

    // Matriz liga->liga (grafo contraído a nivel de ligas)
    map<pair<string, string>, pair<long long, double>> mat;
    for (int u = 0; u < g.N; u++) for (auto& e : g.out[u]) { auto& x = mat[{g.league[u], g.league[e.to]}]; x.first += e.n; x.second += e.fee; }
    ofstream fm(out + "_league_matrix.tsv"); fm << "liga_origen\tliga_destino\tn_traspasos\tcoste_total\n";
    for (auto& kv : mat) fm << kv.first.first << '\t' << kv.first.second << '\t' << kv.second.first << '\t' << (long long)kv.second.second << '\n';

    // Métricas por liga (subgrafo inducido) + grado de cierre del ecosistema
    map<string, int> cnt; for (auto& l : g.league) cnt[l]++;
    ofstream fl(out + "_league_metrics.tsv");
    fl << "liga\tclubes\taristas\tscc_mayor\tdist_media\tdiametro_cota_inf\ttraspasos_internos\tvendidos_fuera\tcomprados_fuera\tcierre_ventas\tcierre_compras\n";
    for (auto& kv : cnt) {
        if (kv.second < 8 || kv.first == "OTROS") continue;
        vector<char> mask(g.N, 0); for (int u = 0; u < g.N; u++) mask[u] = (g.league[u] == kv.first);
        Metrics lm = computeMetrics(g, mask, samples, seed);
        long long internal = 0, outside = 0, inside = 0;
        for (int u = 0; u < g.N; u++) for (auto& e : g.out[u]) {
            bool a1 = mask[u], b1 = mask[e.to];
            if (a1 && b1) internal += e.n; else if (a1) outside += e.n; else if (b1) inside += e.n;
        }
        fl << kv.first << '\t' << lm.nodes << '\t' << lm.edges << '\t' << lm.largest << '\t' << lm.avgDist << '\t' << lm.diam << '\t' << internal << '\t' << outside << '\t' << inside << '\t'
           << (internal + outside ? (double)internal / (internal + outside) : 0) << '\t' << (internal + inside ? (double)internal / (internal + inside) : 0) << '\n';
    }
    cout << "[analizar] " << m.nodes << " clubes, " << m.edges << " aristas, SCC mayor=" << m.largest << " (" << 100.0 * m.largest / m.nodes
         << "%), nSCC=" << m.nscc << ", dist media=" << m.avgDist << ", diametro>=" << m.diam << "\n";
    return 0;
}

// ---------------------------------------------------------------- path (Dijkstra x3 pesos)
static int findNode(const Graph& g, const string& q, const Stats& st) {
    bool digits = !q.empty() && all_of(q.begin(), q.end(), ::isdigit);
    if (digits) { for (int u = 0; u < g.N; u++) if (g.id[u] == stoll(q)) return u; return -1; }
    auto low = [](string s) { for (auto& c : s) c = tolower(c); return s; };
    string ql = low(q); int best = -1;
    for (int u = 0; u < g.N; u++) {
        string nl = low(g.name[u]);
        if (nl == ql) return u;
        if (nl.find(ql) != string::npos && (best < 0 || st.outN[u] + st.inN[u] > st.outN[best] + st.inN[best])) best = u;
    }
    return best;
}

static int cmdPath(const Graph& g, map<string, string>& a) {
    string out = get(a, "--out", "results/full"); Stats st = nodeStats(g);
    vector<pair<string, string>> pairs;
    if (a.count("--pairs")) { ifstream f(a["--pairs"]); string l; while (getline(f, l)) { auto t = splitTab(l); if (t.size() >= 2 && t[0][0] != '#') pairs.push_back({t[0], t[1]}); } }
    else pairs.push_back({get(a, "--from"), get(a, "--to")});
    ofstream fo(out + "_paths.tsv"); fo << "origen\tdestino\tpeso\tcoste\tsaltos\tcamino\n";
    vector<char> alive(g.N, 1);
    for (auto& p : pairs) {
        int s = findNode(g, p.first, st), t = findNode(g, p.second, st);
        if (s < 0 || t < 0) { cerr << "No encontrado: " << p.first << " / " << p.second << "\n"; continue; }
        for (W w : {W::UNIT, W::INV_N, W::INV_FEE}) {
            vector<int> path; double c = dijkstra(g, s, t, w, path);
            fo << g.name[s] << '\t' << g.name[t] << '\t' << wName(w) << '\t';
            if (c == INF) { fo << "inf\t-\tsin_camino\n"; continue; }
            fo << c << '\t' << path.size() - 1 << '\t';
            for (size_t i = 0; i < path.size(); i++) fo << (i ? " > " : "") << g.name[path[i]];
            fo << '\n';
        }
    }
    cout << "[camino] escrito " << out << "_paths.tsv\n"; return 0;
}

// ---------------------------------------------------------------- robust (E3)
static vector<int> rankBy(const Graph& g, const vector<double>& score) {
    vector<int> o(g.N); for (int i = 0; i < g.N; i++) o[i] = i;
    stable_sort(o.begin(), o.end(), [&](int x, int y) { return score[x] > score[y]; });
    return o;
}

static int cmdRobust(const Graph& g, map<string, string>& a) {
    string out = get(a, "--out", "results/full");
    int reps = stoi(get(a, "--reps", "20")), samples = stoi(get(a, "--samples", "100")); unsigned seed = stoul(get(a, "--seed", "1"));
    vector<int> ks; { stringstream ss(get(a, "--ks", "0,5,10,20,40")); string t; while (getline(ss, t, ',')) ks.push_back(stoi(t)); }
    Stats st = nodeStats(g); int kmax = *max_element(ks.begin(), ks.end());
    vector<double> sp(g.N), se(g.N), dg(g.N), tr(g.N);
    for (int u = 0; u < g.N; u++) { sp[u] = st.inFee[u]; se[u] = st.outFee[u]; dg[u] = g.out[u].size() + g.in[u].size(); tr[u] = st.outN[u] + st.inN[u]; }
    map<string, vector<int>> det = {{"top_gasto", rankBy(g, sp)}, {"top_ventas", rankBy(g, se)}, {"top_grado", rankBy(g, dg)}, {"top_traspasos", rankBy(g, tr)}};
    ofstream fo(out + "_robust.tsv");
    fo << "estrategia\trep\tk\tnodos\taristas\tn_scc\tscc_mayor\tscc_mayor_frac\tdist_media\tdiametro_cota_inf\tfrac_alcanzable\teliminados\n";
    auto run = [&](const string& name, int rep, const vector<int>& order) {
        for (int k : ks) {
            vector<char> alive(g.N, 1); string removed;
            for (int i = 0; i < k && i < g.N; i++) { alive[order[i]] = 0; if (name != "aleatorio" && k == kmax) removed += (i ? "|" : "") + g.name[order[i]]; }
            Metrics m = computeMetrics(g, alive, samples, seed);
            fo << name << '\t' << rep << '\t' << k << '\t' << m.nodes << '\t' << m.edges << '\t' << m.nscc << '\t' << m.largest << '\t' << (double)m.largest / g.N
               << '\t' << m.avgDist << '\t' << m.diam << '\t' << m.reachFrac << '\t' << removed << '\n';
        }
    };
    for (auto& kv : det) run(kv.first, 0, kv.second);
    for (int r = 0; r < reps; r++) {
        vector<int> perm(g.N); for (int i = 0; i < g.N; i++) perm[i] = i;
        mt19937 rng(seed + 1000 + r);
        for (int i = 0; i < min(kmax, g.N); i++) { int j = i + rng() % (g.N - i); swap(perm[i], perm[j]); }
        run("aleatorio", r, perm);
    }
    cout << "[robustez] escrito " << out << "_robust.tsv\n"; return 0;
}

int main(int argc, char** argv) {
    if (argc < 2) { cerr << "Uso: grafos {analyze|path|robust} --nodes N --edges E --out PREFIX ...\n"; return 1; }
    string cmd = argv[1]; auto a = parseArgs(argc, argv);
    Graph g = loadGraph(get(a, "--nodes"), get(a, "--edges"));
    if (cmd == "analyze") return cmdAnalyze(g, a);
    if (cmd == "path") return cmdPath(g, a);
    if (cmd == "robust") return cmdRobust(g, a);
    cerr << "Comando desconocido\n"; return 1;
}
