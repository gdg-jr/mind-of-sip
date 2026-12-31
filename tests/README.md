# Tests

End-to-end and unit checks for Mind of SIP. Everything here uses **made-up data**: `mockdata.py` stands in for the MFApi calls, and the importer tests build their own statements (CSV, Excel, JSON and PDFs; `pdf_layouts.py` draws PDFs in random layouts). Never put real statement data (folio, PAN, names, addresses, e-mail) in this folder.

Run everything: `bash tests/run_all.sh` (sequential: the browser tests share port 8765). One file: `cd tests && ANYFUND=1 python3 -I ui82.py`.

Needs: `pip install -r requirements.txt playwright reportlab httpx2` (httpx2 is what the newest Starlette test client uses; only the tests need it) and `playwright install chromium`.

- `ui*.py`: browser tests (Playwright) of the React front end against `serve_mock.py`. The number is the version that added the check.
- `test_*.py`: API and unit tests (accounts, admin, importer, tax, sites, favicon, de-duplication).
- A test that fails in a full run but passes alone (ui67, ui71) is a known timing flake.
- Tests print the version label of the app; when `VERSION` in `app/main.py` changes, update it with `sed -i 's/Vold/Vnew/g' tests/*.py`.
