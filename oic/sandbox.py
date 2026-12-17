"""Only files cross the boundary. This process has no application credentials."""

import json
import subprocess
import sys
import time
from pathlib import Path


def run(content, ext):
    result = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).with_name("parser.py")), ext],
        input=content,
        capture_output=True,
        timeout=32,
        env={"LANG": "C.UTF-8"},
    )
    if result.returncode or len(result.stdout) > 16000:
        raise ValueError()
    return json.loads(result.stdout)


def publish(path, content):
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)


def process_pending(root):
    (root / "heartbeat").touch()
    for source in root.glob("*.in"):
        try:
            ext = source.name.split(".")[1]
            response = run(source.read_bytes(), "." + ext)
        except Exception:
            response = {"failed": True}
        if source.exists():
            publish(source.with_suffix(".out"), json.dumps(response).encode())


if __name__ == "__main__":
    root = Path("/spool")
    while True:
        process_pending(root)
        time.sleep(0.5)
