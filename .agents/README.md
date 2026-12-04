# Engineering records

This repository owns the example applications and their deployment guides. Record decisions in English under `notes/YYYY-MM-DD-topic.md`. Add dated verification results under `evidence/verify/`, including the commands, observed behavior and limits. Keep merged records as history. Never include credentials or customer data.

To check the Codex example from its directory on Linux, install `serving/requirements.txt` in a Python 3.10 virtual environment, run `npm ci --prefix sandbox --include=optional --ignore-scripts`, then run `PATH="$PWD/sandbox/node_modules/.bin:$PATH" python -m unittest discover -s tests -v`. The integration test uses the actual pinned Codex executable and a local Responses fixture.
