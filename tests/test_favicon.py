import os as _os; _HERE = _os.path.dirname(_os.path.abspath(__file__)); _ROOT = _os.path.dirname(_HERE)   # tests/ lives inside the repo: paths are found from this file, nothing is hardcoded
# V87: the tab icon is served without signing in (accounts mode and the older shared-password page), and the page points to it.
import os, sys, tempfile
d = tempfile.mkdtemp(prefix="sipfav")
os.environ.update(SIP_ACCOUNTS="1", SIP_DB_URL="sqlite:///" + d + "/t.db", SIP_SECRET="x" * 40, SIP_DATA_DIR=d, SIP_PASSWORD="shared pass 12345")
sys.path.insert(0, _ROOT); sys.path.insert(0, _HERE)
import mockdata; mockdata.install()
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app, base_url="http://testserver"); bad = 0
def chk(n, ok):
    global bad; bad += (not ok); print(("ok   " if ok else "FAIL ") + n)
r = c.get("/favicon.ico"); chk("favicon.ico 200, icon type, not signed in", r.status_code == 200 and "icon" in r.headers["content-type"] and r.content[:4] == b"\x00\x00\x01\x00")
r = c.get("/static/favicon.png"); chk("favicon.png 200 png", r.status_code == 200 and r.content[:4] == b"\x89PNG")
r = c.get("/static/apple-touch-icon.png"); chk("apple-touch-icon 200 png", r.status_code == 200 and r.content[:4] == b"\x89PNG")
h = c.get("/").text; chk("page links the icon", 'rel="icon"' in h and "/static/favicon.png" in h and "apple-touch-icon" in h)
from PIL import Image; import io
im = Image.open(io.BytesIO(c.get("/static/favicon.png").content)); chk("64x64 with transparent corners", im.size == (64, 64) and im.convert("RGBA").getpixel((0, 0))[3] == 0)
print("FAILURES:", bad); sys.exit(1 if bad else 0)
