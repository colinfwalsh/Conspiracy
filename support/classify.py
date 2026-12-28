"""Offline Laya binding. Keep one short-lived CPU reader per desktop user."""
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

QUESTION = {"tier": {
    "type": "choice",
    "instructions": "How much reasoning is required to complete this coding task?",
    "criteria": {
        "fast": "Trivial, small edits or simple documentation, no reasoning required",
        "standard": "Typical coding, bug fix, tests or feature implementation",
        "deep": "Complex architecture or hard debugging requiring extensive reasoning",
    },
}, "category": {
    "type": "choice",
    "instructions": "Which type of work best describes the primary deliverable?",
    "criteria": {
        "writing": "Documentation, copy editing or explaining code",
        "testing": "Writing tests, validating behavior, reviewing a patch",
        "design": "Architecture, planning, interface or UI design",
        "coding": "Implementing features, debugging, refactoring or fixing code",
    },
}}
home = Path(sys.prefix).parent
sock = home / "classifier-v2.sock"


def serve():
    os.environ.update(HF_HUB_OFFLINE="1", OMP_NUM_THREADS="6", TOKENIZERS_PARALLELISM="false")
    import laya
    model = laya.Agent(str(home / "laya"), device="cpu", vegaml=False)
    with socket.socket(socket.AF_UNIX) as server:
        sock.unlink(missing_ok=True)
        server.bind(str(sock))
        server.listen(16)
        server.settimeout(300)
        try:
            while True:
                try:
                    conn, _ = server.accept()
                except TimeoutError:
                    return
                with conn:
                    conn.settimeout(5)
                    try:
                        with conn.makefile("rb") as stream:
                            text = stream.read(65536).decode()
                        answers = model.predict(text, QUESTION)["answers"]
                        result = {key: default if answers[key].get("route") == "review"
                                  else answers[key]["choice"]
                                  for key, default in (("tier", "standard"), ("category", "coding"))}
                        conn.sendall(json.dumps(result).encode())
                    except (ValueError, OSError):
                        continue
        finally:
            sock.unlink(missing_ok=True)


def classify(task):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(25)
        client.connect(str(sock))
        client.sendall(task[:12000].encode())
        client.shutdown(socket.SHUT_WR)
        with client.makefile("rb") as stream:
            return stream.read(512).decode()


def request(task):
    with (home / "classifier.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            return classify(task)
        except (ConnectionRefusedError, FileNotFoundError):
            pass
        with (home / "classifier.log").open("w") as log:
            proc = subprocess.Popen([sys.executable, "-I", __file__], start_new_session=True,
                                    stdin=subprocess.DEVNULL, stdout=log, stderr=log)
        for _ in range(600):
            if proc.poll() is not None:
                break
            try:
                return classify(task)
            except (ConnectionRefusedError, FileNotFoundError):
                time.sleep(.05)
        raise SystemExit(f"Could not start Laya. See {home}/classifier.log")


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) == 1:
        serve()
    else:
        print(request(sys.argv[1]))
