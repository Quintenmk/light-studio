"""Takes a picture of the 3D room without opening a window:  python ui/3d/shot.py out.png "view=Room&hour=14" [width height]

Serves this folder on this PC only for a moment and lets Edge draw the page without a window."""
import functools
import http.server
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def shoot(out, query="", width=1280, height=720, page="ui/3d/try.html", tries=4):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    edge = next(Path(os.environ[v]) / "Microsoft/Edge/Application/msedge.exe" for v in ("ProgramFiles(x86)", "ProgramFiles")
                if (Path(os.environ[v]) / "Microsoft/Edge/Application/msedge.exe").exists())
    out = Path(out).resolve()
    out.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run([str(edge), "--headless=new", f"--user-data-dir={profile}", "--no-first-run", "--hide-scrollbars", "--use-angle=d3d11",
                        "--force-device-scale-factor=1", f"--window-size={width},{height}", "--virtual-time-budget=6000", f"--screenshot={out}",
                        f"http://127.0.0.1:{server.server_port}/{page}?{query}"], check=True, timeout=60, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(300):  # Edge draws on after this command returns
            if out.exists() and out.stat().st_size:
                break
            time.sleep(0.1)
        time.sleep(0.3)
    server.shutdown()
    if out.exists() and out.stat().st_size < 9000 and tries > 1:  # nearly empty: taken before the room was drawn
        shoot(out, query, width, height, page, tries - 1)


if __name__ == "__main__":
    shoot(*sys.argv[1:3], *map(int, sys.argv[3:5]))
    print(sys.argv[1])
