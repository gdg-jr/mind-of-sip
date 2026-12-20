"""Starts the app. Keeping a handle on the server lets the 'Close app' button stop it cleanly.
Usage: python run_server.py [port]"""
# socket: to test whether the port is free; uvicorn: the web server that runs the FastAPI app in app/main.py.
import socket
import sys

import uvicorn

from app import main

# Port from the command line, 8080 if none is given (run.bat uses the default).
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
HOST_NAME = "SIP_Standalone_gdgJr.localhost"    # any *.localhost name points at this computer in Chrome, Edge and Firefox
ADDRESS = f"http://{HOST_NAME}:{port}"

with socket.socket() as probe:               # is something (e.g. an earlier copy) already using the port?
    if probe.connect_ex(("127.0.0.1", port)) == 0:
        print(f"\nPort {port} is already in use. SIP Calculator may already be running (another copy), or another program has the port.")
        print(f"If it is SIP Calculator, that OLD copy is what your browser shows. Close it first (Close app button, or end python.exe in Task Manager), then run this again.")
        input("\nPress Enter to close this window...")
        sys.exit(1)

# Listens on 127.0.0.1 only, so other computers on your network cannot reach it.
server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port, log_level="warning"))
main.SERVER = server          # the Close button asks this server to finish up and exit
from pathlib import Path
print("\n  SIP Calculator is running")
print(f"  Version : {main.VERSION}")
print(f"  Folder  : {Path(__file__).resolve().parent}")
print(f"  Address : {ADDRESS}")
print(f"  (same thing: http://127.0.0.1:{port})")
print("  To stop : click 'Close app' in the page, or press Ctrl+C here\n")
try:
    # Runs until the Close app button or Ctrl+C.
    server.run()
except KeyboardInterrupt:
    # Ctrl+C in the window: uvicorn has already shut down cleanly, so just say so (no traceback)
    print("\nSIP Calculator stopped.")
sys.exit(0)
