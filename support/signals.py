"""Bounded adapters for Omarchy's local usage cache, project files and Ollama."""
import datetime
import http.client
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import time

STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "omarchy/agents"
MANIFESTS = {"Cargo.toml", "go.mod", "package.json", "pyproject.toml", "requirements.txt",
             "CMakeLists.txt", "package.blood", "build.gradle", "pom.xml", "Gemfile"}
FILE = re.compile(r"(?<![\w./-])(?:[\w-]+/)*[\w-]+\.[a-zA-Z0-9_+-]+")
IMPORT = re.compile(rb"(?m)^\s*(?:import |from |use |#include|require\(|mod |export .* from )")


def read(path, limit):
    # Never follow a final symlink, block on a FIFO, or slurp a generated file.
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW), "rb") as stream:
            if stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return stream.read(limit)
    except OSError:
        pass
    return b""


def context(root, task):
    mentioned = list(dict.fromkeys(FILE.findall(task)))[:32]
    files, snippets, manifests = [], {}, set()
    lines = imports = 0
    for name in mentioned:
        path = root / name
        try:
            if not path.resolve().is_relative_to(root) or not path.is_file():
                continue
        except (OSError, RuntimeError, ValueError):
            continue
        files.append(name)
        if path.name in MANIFESTS:
            manifests.add(name)
        data = read(path, 32768)
        if b"\0" not in data:
            lines += len(data.splitlines())
            imports += len(IMPORT.findall(data))
            snippets[name] = data
    manifests.update(name for name in MANIFESTS if (root / name).is_file())
    # Only split a complete list of independent, explicitly scoped assignments.
    parts, owned = [], set()
    for line in task.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*(?:[-*]|\d+[.)])\s+(?:\[ \]\s+)?(.+)", line)
        paths = set(FILE.findall(line))
        if (not match or not paths or paths & owned or len(parts) >= 8 or len(paths | owned) > 32 or
                re.search(r"\b(then|after|before|depend\w*|previous|first|above|once|based on)\b", line, re.I)):
            parts = []
            break
        for a in paths:
            for b in owned:
                if (Path(a).stem == Path(b).stem or Path(a).stem.encode() in snippets.get(b, b"")
                        or Path(b).stem.encode() in snippets.get(a, b"")):
                    return dict(files=files, lines=lines, imports=imports, manifests=sorted(manifests), parts=[])
        parts.append(match[1])
        owned.update(paths)
    return dict(files=files, lines=lines, imports=imports, manifests=sorted(manifests),
                parts=parts if len(parts) > 1 else [])


def peak(entry, record):
    if entry.get("stale") or record.get("limitsStale"):
        return -1
    fetched = record.get("limitsFetchedAt")
    if isinstance(fetched, (int, float)) and time.time() - fetched / 1000 > 1800:
        return -1
    values = []
    for window in entry.get("limits") or []:
        if not isinstance(window, dict):
            continue
        fraction = window.get("percent")
        if not isinstance(fraction, (float, int)) or not 0 <= fraction <= 1:
            continue
        if window.get("resetsAt"):
            try:
                if datetime.datetime.fromisoformat(window["resetsAt"].replace("Z", "+00:00")).timestamp() <= time.time():
                    fraction = 0
            except (AttributeError, ValueError, OSError, OverflowError):
                continue
        values.append(int(fraction * 100))
    return max(values, default=-1)


def limit_marker(name, account):
    key = hashlib.sha256((name + "/" + account).encode()).hexdigest()
    return STATE.parents[1] / "conspiracy" / "limits" / key


def cooling(name, account):
    # A live notice can precede the desktop collector by several minutes.
    try:
        age = time.time() - limit_marker(name, account).stat().st_mtime
        return 0 <= age < 900
    except OSError:
        return False


def quotas(names):
    for name in sorted(set(names)):
        if not re.fullmatch("[a-z0-9-]+", name):
            continue
        try:
            record = json.loads(read(STATE / "usage" / (name + ".json"), 2097152))
            if not isinstance(record, dict):
                continue
        except (ValueError, RecursionError):
            record = {}
        ready = record.get("ready") is not False
        if name in {"codex", "claude"} and (STATE / "accounts" / (name + ".json")).is_file():
            try:
                output = subprocess.check_output(["omarchy-agent-account-list", name, "--json"],
                                                 timeout=2, stderr=subprocess.DEVNULL)
                group = json.loads(output)[0]
                for account in group["accounts"]:
                    key = account["id"]
                    info = next((a for a in record.get("accounts") or [] if a.get("id") == key), {})
                    used = peak({**account, "stale": info.get("stale")}, record)
                    yield dict(name=name, account=key, active=account["active"], ready=account["signedIn"],
                               home=account["home"], used=used, threshold=group["threshold"],
                               cooling=cooling(name, key))
                continue
            except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError, AttributeError):
                pass
        yield dict(name=name, account="", active=True, ready=ready, home="", used=peak(record, record),
                   threshold=95, cooling=cooling(name, ""))


def ollama(port):
    # Only loopback. Never pull, warm up, or generate tokens during routing.
    client = http.client.HTTPConnection("127.0.0.1", port, timeout=.35)
    try:
        def request(path, body=None):
            client.request("POST" if body else "GET", path, json.dumps(body) if body else None)
            response = client.getresponse()
            if response.status != 200:
                raise ValueError("Ollama unavailable")
            return json.loads(response.read(2097152))

        tags = request("/api/tags")["models"]
        tags.sort(key=lambda m: (not m["name"].startswith("qwen4:"), not m["name"].endswith(":latest"), m["name"]))
        deadline = time.monotonic() + .6
        for tag in tags[:24]:
            if time.monotonic() > deadline:
                break
            name = tag["name"]
            if tag.get("remote_model") or tag.get("remote_host") or "cloud" in name.lower():
                continue
            if not re.fullmatch(r"[\w./:-]+", name):
                continue
            info = request("/api/show", {"model": name})
            if info.get("remote_model") or info.get("remote_host") or "tools" not in info.get("capabilities", []):
                continue
            yield name
    except (OSError, http.client.HTTPException, ValueError, TypeError, KeyError, AttributeError):
        pass
    finally:
        client.close()


if __name__ == "__main__":
    root, task, port, *names = sys.argv[1:]
    print(json.dumps({"context": context(Path(root).resolve(), task), "quotas": list(quotas(names)),
                      "local": list(ollama(int(port))) if port else []}))
