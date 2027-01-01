#!/usr/bin/env bash
# Runs the whole test suite, one file after another (they share port 8765 and must NOT run in parallel).
# Usage:  bash tests/run_all.sh           (from the repo root, or from anywhere)
# Needs:  pip install -r requirements.txt  plus  pip install playwright reportlab && playwright install chromium
# A file counts as failed when it prints "FAIL ..." lines or a Python traceback. ui67 and ui71 are known timing flakes: rerun a failed file alone before worrying.
# All data is made up (mockdata.py replaces the MFApi calls); no real statement data belongs in this folder.
cd "$(dirname "$0")" || exit 1
export ANYFUND=1                      # older tests type made-up fund names; see serve_mock.py
pkill -f serve_mock.py 2>/dev/null
bad=0
for p in ui25 ui41 ui43 ui58 ui59 ui6[1-9] ui70 ui7[1-9] ui8[0-6] test_accounts test_admin test_amfi test_dedupe test_favicon test_holidays test_import test_pdf test_sites test_tax test_v77 test_v77_api; do
  for f in $(ls $p.py 2>/dev/null | sed 's/\.py$//'); do
  out=$(timeout 300 python3 -I "$f.py" 2>&1)
  n=$(echo "$out" | grep -c "^FAIL "); t=$(echo "$out" | grep -c Traceback)
  if [ "$n" != 0 ] || [ "$t" != 0 ]; then echo "$f.py  FAIL=$n TRACEBACK=$t"; bad=1; else echo "$f.py  ok"; fi
  done
done
echo "ALLDONE bad=$bad"; exit $bad
