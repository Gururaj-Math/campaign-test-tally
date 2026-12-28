# tally

A small personal ledger: a command line and an HTTP API over one file of transactions.
Python 3.11 or later, standard library only.

```
python3 -m tally add 2026-01-31 "Tesco" -45.10
python3 -m tally import bank.csv
python3 -m tally list --month 2026-01
python3 -m tally report 2026-01 [--json]
python3 -m tally export
python3 -m tally categorize
python3 -m tally serve --port 8765
```

The ledger is `./tally.jsonl`, or `--file`, or `$TALLY_FILE`. `--rules FILE` replaces the built-in category rules.

## Layout

| Module | What it does |
| --- | --- |
| `tally/money.py` | Amounts as whole cents: reading, printing, splitting, percentages |
| `tally/dates.py` | Dates in several spellings, months, ISO weeks |
| `tally/models.py` | A transaction and its checks |
| `tally/rules.py` | Category rules: regular expressions with priorities |
| `tally/store.py` | The ledger file, one JSON object a line |
| `tally/csvio.py` | CSV import and export |
| `tally/report.py` | The monthly report |
| `tally/cli.py` | The command line and exit codes |
| `tally/server.py` | The HTTP API |

## Tests

```
make unit          # unit tests of the modules
make conformance   # black-box cases, in conformance/cases
make test          # both
```

The conformance cases run the program as a user would and compare exit codes, output, error
output, the ledger file and HTTP answers. They can check any build of tally:

```
TALLY_BIN=/path/to/another/tally python3 conformance/run.py
```

Tested from aiden
