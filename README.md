# Mercado de fichajes como grafo dirigido de clubes (AED1 – Actividad Tema 4)

**Objetivo:** modelar los traspasos de fútbol como un grafo dirigido (nodo = club, arista A→B = traspasos de A a B, con `n_transfers` y `total_fee`) para
(1) identificar canteras exportadoras y destinos finales (SCC + condensación + bow-tie), (2) medir la conectividad antes/después de la pandemia, (3) estudiar la robustez del mercado al eliminar clubes influyentes.

## Reproducir (Linux/macOS, g++ ≥ 9, Python 3.9+ con pandas y matplotlib)
```bash
pip install pandas matplotlib
# 1. Descargar de Kaggle/GitHub (dcaribou/transfermarkt-datasets) transfers.csv y clubs.csv  ->  data/
# 2. Todo el pipeline:
make all                    # compila, preprocesa (full/pre/post), ejecuta C++, genera gráficas en results/
make all FLAGS=--merge-filiales   # variante: fusiona filiales/juveniles con su club matriz
make test                   # prueba rápida con datos SINTÉTICOS (no usar para conclusiones)
```
Todo es determinista (semillas fijas; muestreo propio con `mt19937` + módulo). Dos ejecuciones dan ficheros idénticos.

## Estructura
| Ruta | Contenido |
|---|---|
| `python/preprocess.py` | CSV Kaggle → `nodes.tsv` / `edges.tsv` (limpieza, ventana temporal, agregación) |
| `cpp/grafo.hpp` | Grafo, **Kosaraju iterativo**, **BFS**, **Dijkstra** (3 pesos), métricas |
| `cpp/main.cpp` | Comandos `analyze`, `path`, `robust` |
| `python/plots.py` | Gráficas (robustez, pre/post, ligas, bow-tie) |
| `data/pairs.tsv` | Pares origen→destino para E4 (editable; admite nombre o `club_id`) |

## Experimentos
- **E1 (ligas):** `*_league_metrics.tsv` (SCC, distancias y *cierre_ventas / cierre_compras* = fracción de traspasos que se quedan dentro de la liga) y `*_league_matrix.tsv` (grafo contraído a ligas).
- **Canteras/destinos:** `full_scc_nodes.tsv` (bow-tie NUCLEO/ENTRADA/SALIDA/RESTO, rol FUENTE/SUMIDERO en la condensación, `balance` = traspasos de salida − entrada (positivo = exportador)).
- **E2 (pandemia):** 2017-19 vs 2021-23, en dos versiones: sin igualar (`pre`/`post`) y con el mismo nº de traspasos (`pre_eq`/`post_eq`, `NEQ` en el Makefile) para descartar que la diferencia se deba solo al tamaño → `pre_post*_table.tsv`, `fig_pre_post*.png`.
- **Subgrafo `core`:** solo clubes con liga asignada (mejor cobertura de datos).
- **E3 (robustez):** eliminar k clubes por `top_gasto`, `top_ventas`, `top_grado`, `top_traspasos` vs `aleatorio` (20 repeticiones) → `*_robust.tsv`.
- **E4 (Dijkstra):** pesos `unitario` (=BFS), `inv_traspasos` = 1/n_traspasos, `inv_coste` = 1/(1+coste en M€) → `*_paths.tsv`.

## Decisiones de limpieza (justificar en la memoria)
Se excluyen "Without Club", "Retired", etc.; autobucles; fechas fuera de ventana (incluye futuras); clubes sin liga → `OTROS`; filiales fusionables (heurística por nombre, opcional).
**Revisar con los datos reales:** si las cesiones se identifican en `transfers.csv` y si conviene excluirlas (comparar con y sin).

## Registro de uso de IA (rellenar durante el trabajo)
| Fecha | Herramienta | Prompt/uso | Qué se aceptó | Qué se corrigió/verificó |
|---|---|---|---|---|
| | Claude | Diseño del pipeline y código C++/Python | Estructura, Kosaraju, Dijkstra | Validado contra NetworkX (SCC y Dijkstra) |

## Reparto
Alumno A: preprocesado, SCC/bow-tie, E1, E2 · Alumno B: BFS/Dijkstra, E3, E4, gráficas · Ambos: memoria y comprensión de todo el código.

## Limitaciones a discutir en la memoria
- `clubs.csv` solo trae ~800 clubes con liga; el resto son `OTROS`.
- Posible **sesgo de selección** del dataset (historial de jugadores de clubes seguidos): bow-tie IN grande / OUT pequeño y menos traspasos en ventanas antiguas podrían ser artefactos de muestreo.
- Los clubes seguidos (en `clubs.csv`) nunca se fusionan; la fusión de filiales es una heurística por nombre.

## Nota sobre el idioma
Cabeceras de los TSV, roles, mensajes y gráficas están en español. Los nombres de los ficheros (`*_summary.tsv`, `*_robust.tsv`...) y los parámetros de línea de comandos (`--nodes`, `--edges`...) se mantienen en inglés por compatibilidad.

## Comandos extra
- `make e2_semillas NEQ=27000 FLAGS=--merge-filiales`: E2 con 10 semillas de submuestreo → `e2_semillas_resumen.tsv`, `fig_e2_semillas.png`.
- `make robusto_core FLAGS=...`: E3 ampliado en el subgrafo con liga (k hasta 320, distancias exactas) → `core_grande_robust.tsv`.
- Rankings: `top_exportadoras.tsv` (por `ratio_salida`, mín. 30 traspasos) y `top_exportadoras_balance.tsv` (por volumen).
- `make serie_anual NSERIE=9000 FLAGS=--merge-filiales`: conectividad por ventanas móviles de 3 años con el mismo nº de traspasos (separa tendencia de efecto pandemia) → `serie_anual*.tsv`, `fig_serie_anual.png`.
- `make serie_anual_core FLAGS=--merge-filiales`: la serie temporal solo con clubes con liga (control frente al sesgo de cobertura) → `serie_anual_core*.tsv`, `fig_serie_anual_core.png`; `serie_anual_placebo*.tsv` compara el cambio previo con el que cruza la pandemia.
