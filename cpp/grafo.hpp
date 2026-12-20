// grafo.hpp - Grafo dirigido de clubes + algoritmos (Kosaraju, BFS, Dijkstra)
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <map>
#include <queue>
#include <random>
#include <sstream>
#include <string>
#include <unordered_map>
#include <vector>

struct Edge { int to; int n; double fee; };   // n = nº traspasos, fee = suma de costes (EUR)

struct Graph {
    int N = 0;
    long long M = 0;
    std::vector<long long> id;
    std::vector<std::string> name, league;
    std::vector<std::vector<Edge>> out, in;   // in[v] guarda aristas inversas (to = origen)
};

inline std::vector<std::string> splitTab(const std::string& s) {
    std::vector<std::string> r; std::string cur;
    for (char c : s) { if (c == '\t') { r.push_back(cur); cur.clear(); } else if (c != '\r') cur += c; }
    r.push_back(cur); return r;
}

inline Graph loadGraph(const std::string& nodesPath, const std::string& edgesPath) {
    Graph g; std::unordered_map<long long, int> idx;
    std::ifstream fn(nodesPath); if (!fn) { std::cerr << "No se puede abrir " << nodesPath << "\n"; exit(1); }
    std::string line; std::getline(fn, line);  // cabecera: club_id name league
    while (std::getline(fn, line)) {
        auto t = splitTab(line); if (t.size() < 3) continue;
        idx[std::stoll(t[0])] = g.N++;
        g.id.push_back(std::stoll(t[0])); g.name.push_back(t[1]); g.league.push_back(t[2]);
    }
    g.out.assign(g.N, {}); g.in.assign(g.N, {});
    std::ifstream fe(edgesPath); if (!fe) { std::cerr << "No se puede abrir " << edgesPath << "\n"; exit(1); }
    std::getline(fe, line);  // cabecera: from to n_transfers total_fee
    while (std::getline(fe, line)) {
        auto t = splitTab(line); if (t.size() < 4) continue;
        auto a = idx.find(std::stoll(t[0])), b = idx.find(std::stoll(t[1]));
        if (a == idx.end() || b == idx.end()) continue;
        int n = std::stoi(t[2]); double f = std::stod(t[3]);
        g.out[a->second].push_back({b->second, n, f});
        g.in[b->second].push_back({a->second, n, f});
        g.M++;
    }
    return g;
}

// ---------------- Kosaraju (iterativo) sobre el subgrafo de nodos vivos ----------------
struct SCC { std::vector<int> comp; int ncomp = 0; std::vector<int> size; int largest = -1; };

inline SCC kosaraju(const Graph& g, const std::vector<char>& alive) {
    int N = g.N; std::vector<char> vis(N, 0); std::vector<int> order; order.reserve(N);
    std::vector<std::pair<int, size_t>> st;
    // 1) DFS en G para obtener el orden de finalización
    for (int s = 0; s < N; s++) {
        if (!alive[s] || vis[s]) continue;
        vis[s] = 1; st.push_back({s, 0});
        while (!st.empty()) {
            int u = st.back().first; size_t& i = st.back().second;
            if (i < g.out[u].size()) {
                int v = g.out[u][i++].to;
                if (alive[v] && !vis[v]) { vis[v] = 1; st.push_back({v, 0}); }
            } else { order.push_back(u); st.pop_back(); }
        }
    }
    // 2) DFS en el grafo traspuesto en orden inverso de finalización
    SCC r; r.comp.assign(N, -1); std::vector<int> stack;
    for (int k = (int)order.size() - 1; k >= 0; k--) {
        int s = order[k]; if (r.comp[s] != -1) continue;
        int c = r.ncomp++; r.size.push_back(0); r.comp[s] = c; stack.push_back(s);
        while (!stack.empty()) {
            int u = stack.back(); stack.pop_back(); r.size[c]++;
            for (auto& e : g.in[u]) if (alive[e.to] && r.comp[e.to] == -1) { r.comp[e.to] = c; stack.push_back(e.to); }
        }
    }
    for (int c = 0; c < r.ncomp; c++) if (r.largest == -1 || r.size[c] > r.size[r.largest]) r.largest = c;
    return r;
}

// ---------------- BFS (distancias en nº de saltos) ----------------
inline void bfs(const Graph& g, const std::vector<char>& alive, int s, std::vector<int>& dist) {
    std::fill(dist.begin(), dist.end(), -1);
    std::queue<int> q; dist[s] = 0; q.push(s);
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (auto& e : g.out[u]) if (alive[e.to] && dist[e.to] < 0) { dist[e.to] = dist[u] + 1; q.push(e.to); }
    }
}

// BFS multifuente hacia delante (out) o hacia atrás (in): marca alcanzables
inline std::vector<char> reachFrom(const Graph& g, const std::vector<int>& sources, bool forward) {
    std::vector<char> seen(g.N, 0); std::queue<int> q;
    for (int s : sources) { seen[s] = 1; q.push(s); }
    while (!q.empty()) {
        int u = q.front(); q.pop();
        for (auto& e : (forward ? g.out[u] : g.in[u])) if (!seen[e.to]) { seen[e.to] = 1; q.push(e.to); }
    }
    return seen;
}

// ---------------- Dijkstra con 3 pesos ----------------
enum class W { UNIT, INV_N, INV_FEE };
inline const char* wName(W w) { return w == W::UNIT ? "unitario" : w == W::INV_N ? "inv_traspasos" : "inv_coste"; }
inline double weightOf(const Edge& e, W w) {
    if (w == W::UNIT) return 1.0;
    if (w == W::INV_N) return 1.0 / e.n;                  // más traspasos => arista "más barata"
    return 1.0 / (1.0 + e.fee / 1e6);                      // más dinero (M EUR) => más barata
}
const double INF = std::numeric_limits<double>::infinity();

inline double dijkstra(const Graph& g, int s, int t, W w, std::vector<int>& path) {
    std::vector<double> d(g.N, INF); std::vector<int> par(g.N, -1);
    using P = std::pair<double, int>; std::priority_queue<P, std::vector<P>, std::greater<P>> pq;
    d[s] = 0; pq.push({0, s});
    while (!pq.empty()) {
        auto [du, u] = pq.top(); pq.pop();
        if (du > d[u]) continue;
        if (u == t) break;
        for (auto& e : g.out[u]) {
            double nd = du + weightOf(e, w);
            if (nd < d[e.to]) { d[e.to] = nd; par[e.to] = u; pq.push({nd, e.to}); }
        }
    }
    path.clear();
    if (d[t] == INF) return INF;
    for (int v = t; v != -1; v = par[v]) path.push_back(v);
    std::reverse(path.begin(), path.end());
    return d[t];
}

// ---------------- Métricas globales (SCC + BFS muestreado) ----------------
struct Metrics { int nodes = 0; long long edges = 0; int nscc = 0, largest = 0; double avgDist = 0; int diam = 0; double reachFrac = 0; };

// Muestreo determinista (mt19937 + módulo; no depende de la implementación de la STL)
inline std::vector<int> sampleNodes(std::vector<int> v, int k, unsigned seed) {
    if ((int)v.size() <= k) return v;
    std::mt19937 rng(seed);
    for (int i = 0; i < k; i++) { int j = i + rng() % (v.size() - i); std::swap(v[i], v[j]); }
    v.resize(k); return v;
}

inline Metrics computeMetrics(const Graph& g, const std::vector<char>& alive, int samples, unsigned seed) {
    Metrics m; std::vector<int> nodes;
    for (int u = 0; u < g.N; u++) if (alive[u]) { nodes.push_back(u); for (auto& e : g.out[u]) if (alive[e.to]) m.edges++; }
    m.nodes = nodes.size(); if (m.nodes == 0) return m;
    SCC s = kosaraju(g, alive); m.nscc = s.ncomp; m.largest = s.size[s.largest];
    auto src = sampleNodes(nodes, samples, seed);
    std::vector<int> dist(g.N); double sum = 0; long long cnt = 0, pairs = 0;
    for (int u : src) {
        bfs(g, alive, u, dist);
        for (int v : nodes) { if (v == u) continue; pairs++; if (dist[v] > 0) { sum += dist[v]; cnt++; m.diam = std::max(m.diam, dist[v]); } }
    }
    m.avgDist = cnt ? sum / cnt : 0; m.reachFrac = pairs ? (double)cnt / pairs : 0;
    return m;
}
