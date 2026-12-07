import subprocess
import time
import urllib.request
import os
from urllib.parse import urlparse
from pathlib import Path

def llm_ready(url):
    try:
        return urllib.request.urlopen(url + "/health", timeout=1).status == 200
    except OSError:
        return False

def start_llm(cfg):
    llm = cfg["llm"]
    if llm_ready(llm["url"]):
        return None
    server = Path(llm["server"])
    if not server.exists():
        raise SystemExit(f"no llama-server at {server}: build it, or set llm.server in config.local.yaml")
    port = str(urlparse(llm["url"]).port)                       # "8080", taken from the url
    process = subprocess.Popen(
        [str(server), "-m", llm["model"], "--port", port,
         "-ngl", str(llm["gpu_layers"]), "-c", str(llm["context"]), "--jinja"],
        stdout=open("llm-server.log", "w"), stderr=subprocess.STDOUT,
        env={**os.environ, "LD_LIBRARY_PATH": str(server.resolve().parent)})   # its libraries sit next to it
    ...                                                         # (the waiting part, unchanged)
    print("starting the LLM ...", end="", flush=True)
    while not llm_ready(cfg["llm"]["url"]):
        if process.poll() is not None:                # it died: the reason is in the log
            raise SystemExit("\nthe LLM server stopped; see llm-server.log")
        time.sleep(0.5)
    print(" ready")
    return process