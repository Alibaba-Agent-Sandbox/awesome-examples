# Workshop header verification

Starting from 20d0d30, the packaged page changed only the label in index.html. Compared ZIP members after `python scripts/package_event.py OUTPUT_DIR`. The event test suite (`python -m unittest discover -s tests -p 'test_event*.py'`, 16 tests), `node tests/event_domain.cjs`, `python scripts/check_docs.py` and `git diff --check` passed.

The event FC code update returned HTTP 200. Verified the retrieved ZIP against the build. Chrome displayed “现场实验 / 极速版” at 390 and 1280 pixels on the public page and retained the regional domain instructions. No domain was requested.
