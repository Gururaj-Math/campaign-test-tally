.PHONY: test unit conformance

test: unit conformance

unit:
	python3 -m unittest discover -s tests

conformance:
	python3 conformance/run.py
