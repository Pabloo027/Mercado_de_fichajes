# Uso: make all RAW=data   |   make test
CXX      = g++
CXXFLAGS = -O2 -std=c++17 -Wall -Wextra
RAW     ?= data
R        = results
PY       = python3
FLAGS   ?=
NEQ     ?= 33000
TAGS     = full pre post pre_eq post_eq core
SEEDS    = 1 2 3 4 5 6 7 8 9 10
NSERIE  ?= 9000

all: bin/grafos prep run plots

bin/grafos: cpp/main.cpp cpp/grafo.hpp
	@mkdir -p bin && $(CXX) $(CXXFLAGS) -o $@ cpp/main.cpp

prep:
	@mkdir -p $(R)
	$(PY) python/preprocess.py --raw $(RAW) --out $(R)/g --tag full $(FLAGS)
	$(PY) python/preprocess.py --raw $(RAW) --out $(R)/g --tag pre  --start 2017-01-01 --end 2019-12-31 $(FLAGS)
	$(PY) python/preprocess.py --raw $(RAW) --out $(R)/g --tag post --start 2021-01-01 --end 2023-12-31 $(FLAGS)
	# E2 justo: mismas ventanas con el MISMO nº de traspasos (submuestreo con semilla fija)
	$(PY) python/preprocess.py --raw $(RAW) --out $(R)/g --tag pre_eq  --start 2017-01-01 --end 2019-12-31 --sample-transfers $(NEQ) $(FLAGS)
	$(PY) python/preprocess.py --raw $(RAW) --out $(R)/g --tag post_eq --start 2021-01-01 --end 2023-12-31 --sample-transfers $(NEQ) $(FLAGS)
	# Subgrafo solo de clubes con liga (mejor cobertura de datos)
	$(PY) python/preprocess.py --raw $(RAW) --out $(R)/g --tag core --end 2026-07-06 --only-league-clubs $(FLAGS)

run: bin/grafos
	for t in $(TAGS); do \
	  ./bin/grafos analyze --nodes $(R)/g_nodes_$$t.tsv --edges $(R)/g_edges_$$t.tsv --out $(R)/$$t --samples 300 --seed 1 ; \
	  ./bin/grafos robust  --nodes $(R)/g_nodes_$$t.tsv --edges $(R)/g_edges_$$t.tsv --out $(R)/$$t --ks 0,5,10,20,40 --reps 20 --seed 1 --samples 300 ; \
	  ./bin/grafos path    --nodes $(R)/g_nodes_$$t.tsv --edges $(R)/g_edges_$$t.tsv --out $(R)/$$t --pairs data/pairs.tsv ; \
	done

plots:
	$(PY) python/plots.py $(R)

test:
	$(PY) python/gen_synthetic.py
	$(MAKE) all RAW=data_synth R=results_test FLAGS=--merge-filiales

clean:
	rm -rf bin results results_test data_synth

# E2 estadístico: repetir el submuestreo con 10 semillas y comparar medias/desviaciones
e2_semillas: bin/grafos
	@mkdir -p $(R)/semillas
	for s in $(SEEDS); do \
	  $(PY) python/preprocess.py --raw $(RAW) --out $(R)/semillas/s$$s --tag pre  --start 2017-01-01 --end 2019-12-31 --sample-transfers $(NEQ) --seed $$s $(FLAGS) ; \
	  $(PY) python/preprocess.py --raw $(RAW) --out $(R)/semillas/s$$s --tag post --start 2021-01-01 --end 2023-12-31 --sample-transfers $(NEQ) --seed $$s $(FLAGS) ; \
	  for w in pre post; do \
	    ./bin/grafos analyze --nodes $(R)/semillas/s$${s}_nodes_$$w.tsv --edges $(R)/semillas/s$${s}_edges_$$w.tsv --out $(R)/semillas/s$${s}_$$w --samples 300 --seed 1 ; \
	  done ; \
	done
	$(PY) python/e2_semillas.py $(R)/semillas $(R)

# E3 ampliado sobre el subgrafo de clubes con liga: más k y distancias exactas (BFS desde todos los nodos)
robusto_core: bin/grafos
	./bin/grafos robust --nodes $(R)/g_nodes_core.tsv --edges $(R)/g_edges_core.tsv --out $(R)/core_grande --ks 0,10,20,40,80,160,320 --reps 20 --seed 1 --samples 800
	$(PY) python/plots.py $(R)

# E2 ampliado: serie temporal (ventanas móviles de 3 años, mismo nº de traspasos) para separar tendencia y pandemia
serie_anual: bin/grafos
	$(PY) python/serie_anual.py --raw $(RAW) --out $(R) --n $(NSERIE) --semillas 5 $(FLAGS)

# Control de robustez: la misma serie solo con clubes con liga asignada (cobertura más uniforme)
serie_anual_core: bin/grafos
	$(PY) python/serie_anual.py --raw $(RAW) --out $(R) --n 0 --semillas 5 --solo-liga --etiqueta core $(FLAGS)
