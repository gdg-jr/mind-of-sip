import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
import sys
sys.path.insert(0, _HERE); sys.path.insert(0, _ROOT)
import mockdata; mockdata.install()
import os
# Test-only switch: with ANYFUND=1 every non-empty name counts as a real fund, so older tests that type made-up names ('Keep Fund')
# can still use the Add SIP / Add Lumpsum buttons. ui63 runs WITHOUT it to test the real rule.
if os.environ.get("ANYFUND"):
    from app import calc
    calc.fund_exists = lambda n: (n or "").strip() or None
import uvicorn
from app.main import app
uvicorn.run(app, port=8765, log_level="warning")
