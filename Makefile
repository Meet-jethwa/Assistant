.PHONY: test eval report demo verify chart

PYTHON ?= python3
COMMIT ?= $(shell git rev-parse --short HEAD 2>/dev/null || echo unknown)

test:
	$(PYTHON) -m pytest tests/ -v
	$(PYTHON) scripts/verify_no_fabrication.py

eval:
	docker compose up -d
	docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(COMMIT) computer-agent \
		python3 -u /app/scripts/run_matrix.py

report:
	docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(COMMIT) computer-agent \
		python3 /app/evals/make_report.py
	docker exec -e DISPLAY=:1 -e PYTHONPATH=/app -e GIT_COMMIT=$(COMMIT) computer-agent \
		python3 /app/evals/plot_results.py
	$(PYTHON) scripts/verify_no_fabrication.py

chart:
	docker exec -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent \
		python3 /app/evals/plot_results.py

demo:
	bash scripts/demo.sh

verify:
	$(PYTHON) scripts/verify_no_fabrication.py
