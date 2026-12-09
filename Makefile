DATA ?= ./data
OUT ?= ./out
PYTHON ?= python3

.PHONY: run test benchmark clean
run:
	$(PYTHON) -m src.depot_night --data "$(DATA)" --out "$(OUT)"

test:
	$(PYTHON) -m unittest discover -s tests -v

benchmark:
	$(PYTHON) tests/benchmark.py

clean:
	rm -f $(OUT)/part1_checks.csv $(OUT)/part2_status.csv $(OUT)/part3_timing.csv $(OUT)/part4_schedule.csv
