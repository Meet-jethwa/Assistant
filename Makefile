.PHONY: baseline agentb learn report test verify

baseline:
	docker exec -it -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/run_suite.py --agent A --perturb hostile --repeats 5

agentb:
	docker exec -it -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/run_suite.py --agent B --perturb hostile --repeats 5

learn:
	docker exec -it -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/run_suite.py --agent C --perturb hostile --repeats 5

report:
	docker exec -it -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent python3 /app/evals/make_report.py

test:
	docker exec -it -e DISPLAY=:1 -e PYTHONPATH=/app computer-agent pytest /app/tests

verify:
	bash scripts/verify_no_fabrication.sh

