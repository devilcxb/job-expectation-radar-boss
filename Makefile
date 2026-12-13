.PHONY: all init check preview
PY ?= python3
all:
	$(PY) main.py
init:
	$(PY) main.py --init
check:
	$(PY) scripts/verify.py
preview:
	$(PY) -m http.server 8000 --directory docs
