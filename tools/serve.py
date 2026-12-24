"""Preview docs locally. Binds only to loopback and supports seeking in AAC."""
import argparse
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = (Path(__file__).resolve().parents[1] / "docs").resolve()


class Local(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.do_GET(head=True)

    def do_GET(self, head=False):
        path = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
        if any(x in path for x in (":", "\\", "..", "\0")):
            return self.send_error(404)
        f = (ROOT / path).resolve()
        if not f.is_relative_to(ROOT) or not f.is_file():
            return self.send_error(404)
        size = f.stat().st_size
        start, end = 0, size - 1
        if self.headers.get("Range"):
            m = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers["Range"])
            if not m:
                return self.send_error(416)
            start, end = int(m[1]), min(end, int(m[2] or end))
            if start > end:
                return self.send_error(416)
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        kind = {".m4a": "audio/mp4", ".js": "text/javascript",
                ".css": "text/css"}.get(f.suffix, mimetypes.guess_type(f.name)[0])
        self.send_header("Content-Type", kind or "application/octet-stream")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end-start+1))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if head:
            return
        try:
            with f.open("rb") as source:
                source.seek(start)
                while start <= end:
                    block = source.read(min(end-start+1, 65536))
                    if not block:
                        break
                    self.wfile.write(block)
                    start += len(block)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8072)
    server = ThreadingHTTPServer(("127.0.0.1", p.parse_args().port), Local)
    print(f"http://127.0.0.1:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
