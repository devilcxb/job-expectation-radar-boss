.PHONY: all check preview
all:
	python3 main.py
check:
	python3 scripts/verify.py
preview:
	python3 -m http.server 8000 --directory docs
