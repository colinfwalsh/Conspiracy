"""Exercise the actual CLI, Git, PTYs and tmux without provider accounts or a GPU."""
import concurrent.futures
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

CLI = Path(sys.argv.pop(1)).resolve()


def script(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/bash\nset -eu\n" + body)
    path.chmod(0o700)


class Fleet(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = root = Path(tmp.name)
        self.repo = root / "alpha project"
        self.repo.mkdir()
        self.env = {
            **os.environ, "HOME": str(root), "GIT_CONFIG_GLOBAL": "/dev/null",
            "XDG_STATE_HOME": str(root / "state"), "XDG_DATA_HOME": str(root / "data"),
            "PATH": f"{root}/bin:/usr/bin", "CODEX_HOME": str(root / ".codex"),
            "LC_ALL": "C", "SHELL": "/bin/bash",
        }
        for k in list(self.env):
            if k.startswith("CONSPIRACY_") or k in ("TMUX", "TMUX_PANE"):
                del self.env[k]
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.com",
                 "commit", "--allow-empty", "-qm", "base")
        self.router = root / "data/conspiracy/laya-env/bin/python"
        script(self.router, 'case "$3" in *trivial*) echo fast;; *design*) echo deep;; *) echo standard;; esac\n')
        for agent in ("claude","codex"):
            script(root / "bin" / agent, r'''
printf 'ready %s %s\n' "$CONSPIRACY_ROLE" "$CONSPIRACY_ID"
if [[ "$CONSPIRACY_ROLE" = worker ]]; then
    echo "$PWD"
    printf '%s\n' "$@" > invocation
    sleep 0.2
    echo "finished"
    [[ "$*" != *failme* ]] || exit 7
else
    while IFS= read -r text; do echo "received $text"; done
fi
''')
        snapshot = self.run_cli("list")
        self.parent = snapshot["trees"][0]["id"]
        self.addCleanup(subprocess.run, ["tmux", "-L", snapshot["socket"], "kill-server"],
                        env=self.env, capture_output=True)

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, env=self.env, text=True)

    def run_cli(self, *args, success=True, repo=None):
        command = [CLI, "--json", "--repo", repo or self.repo, *args]
        result = subprocess.run(command, text=True, capture_output=True, timeout=12, env=self.env)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertEqual(result.returncode, 1, (result.stdout, result.stderr))
        self.assertTrue(result.stderr)
        return result.stderr

    def wait_text(self, text):
        for _ in range(75):
            result = self.run_cli("read", self.parent)
            if text in result["text"]:
                return
            time.sleep(.04)
        self.fail(result)

    def test_parallel_workers(self):
        (self.repo / "local").write_text("do not touch")
        prompt = 'trivial docs $(touch injected); "quotes"\nend;'
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            docs = pool.submit(self.run_cli, "spawn", "task/docs", prompt, "codex")
            unit = pool.submit(self.run_cli, "spawn", "task/unit", "design tests", "claude")
            a, b = docs.result(), unit.result()
        self.assertEqual((a["tier"], b["model"]), ("fast", "opus"))
        self.assertNotEqual(a["id"], b["id"])
        for job in [a,b]:
            self.assertEqual(job["parent"], self.parent)
            report = self.run_cli("wait", job["id"], "5")
            self.assertEqual(report["tree"]["state"], "done")
            self.assertIn("finished", report["text"])
            self.assertIn(job["path"], report["text"])
            self.assertFalse((Path(job["path"])/"local").exists())
            self.assertIn("invocation", self.run_cli("changes",repo=job["path"])["text"])
            self.run_cli("send", job["id"], "no", success=False)
        self.assertIn(prompt, (Path(a["path"])/"invocation").read_text())
        self.assertFalse(list(self.base.rglob("injected")))
        self.assertEqual(len(self.run_cli("list")["trees"]), 3)
        self.run_cli("stop", a["id"])
        self.assertTrue((Path(a["path"])/"invocation").exists())
        self.assertEqual(self.git("status","--short"), "?? local\n")

    def test_batch_preflight_and_dispatch(self):
        manifest = self.base / "jobs.json"
        jobs = [{"branch":"cache","task":"design a new cache"},
                {"branch":"docs","task":"trivial docs","agent":"claude"}]
        manifest.write_text(json.dumps(jobs + [jobs[0]]))
        self.run_cli("batch", manifest, success=False)
        self.assertEqual(len(self.run_cli("list")["trees"]), 1)
        manifest.write_text(json.dumps(jobs))
        a, b = self.run_cli("batch", manifest)
        self.assertEqual((a["agent"],b["agent"]),("codex","claude"))
        self.assertEqual((a["tier"],b["tier"]),("deep","fast"))
        self.assertEqual(a["head"],b["head"])
        for job in (a,b):
            self.assertEqual(self.run_cli("wait", job["id"], "5")["tree"]["state"], "done")

    def test_guards_and_exit_status(self):
        self.run_cli("new", "-b", success=False)
        self.run_cli("stop", self.parent[:4], success=False)
        self.run_cli("new", "../bad", success=False)
        self.run_cli("spawn", "bad-provider", "task", "bash", success=False)
        self.assertEqual(len(self.run_cli("list")["trees"]), 1)
        row = self.run_cli("new", "retry")
        self.run_cli("new", "retry", success=False)
        self.run_cli("work", row["id"], "failme")
        report = self.run_cli("wait", row["id"], "5")
        self.assertEqual((report["tree"]["state"], report["tree"]["exit"]), ("failed", "7"))
        self.run_cli("start", row["id"], success=False)
        self.assertEqual(self.run_cli("stop", row["id"])["state"], "idle")

    def test_changes_bounded(self):
        file = self.repo / "test.txt"
        file.write_text("small edit")
        self.git("add", "test.txt")
        self.assertIn("+small edit", self.run_cli("changes")["text"])
        file.write_text("large edit " * 30000)
        result = self.run_cli("changes")["text"]
        self.assertIn("large edit", result)
        self.assertIn("…", result)
        self.assertLess(len(result), 263000)

    def test_routing_and_install(self):
        self.env["CONSPIRACY_CODEX_DEEP"] = "example-deep"
        self.assertEqual(self.run_cli("route","design a stack")["model"], "example-deep")
        script(self.router, 'echo "surprise"\n')
        self.run_cli("spawn", "bad", "ambiguous", success=False)
        self.router.unlink()
        self.assertIn("setup-laya", self.run_cli("spawn", "absent", "task", success=False))
        self.assertEqual(len(self.run_cli("list")["trees"]), 1)
        path = Path(self.run_cli("skill", "install"))
        self.assertTrue((path/"SKILL.md").exists())
        self.run_cli("skill", "install")
        (path/"SKILL.md").write_text("local edits")
        self.run_cli("skill", "install", success=False)
        self.assertEqual((path/"SKILL.md").read_text(), "local edits")

    def rpc(self, control, requests):
        args = [CLI, "--repo", self.repo, "mcp"]
        if control:
            args.extend(["--control", control])
        payload = "".join(json.dumps({"jsonrpc":"2.0","id":i,"method":method,"params":params}) + "\n"
                          for i,(method,params) in enumerate(requests))
        result = subprocess.run(args, input=payload, text=True, timeout=5, capture_output=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line)["result"] for line in result.stdout.splitlines()]

    def test_interactive_and_mcp(self):
        self.run_cli("start", self.parent, "codex")
        self.wait_text("ready parent")
        self.run_cli("start", self.parent, "codex", success=False)
        self.run_cli("send", self.parent, "literal $(date)")
        self.wait_text("received literal $(date)")
        self.run_cli("wait", self.parent, "1", success=False)
        def send(target, text):
            return ("tools/call", {"name":"send","arguments":{"id":target,"text":text}})
        hello, catalog, denied = self.rpc(None, [
            ("initialize",{"protocolVersion":"2025-06-18"}), ("tools/list",{}), send(self.parent,"blocked")])
        self.assertEqual(hello["protocolVersion"],"2025-06-18")
        self.assertEqual(len(catalog["tools"]),2)
        self.assertTrue(denied["isError"])
        replies = self.rpc(self.parent, [
            ("tools/list",{}), send("wrong","blocked"), send(self.parent,"ab\ncd"),
            send(self.parent,"\x1b[0m"), send(self.parent,"remote message"),
            ("tools/call", {"name":"sessions"}), ("tools/call",{"name":"read","arguments":{"id":self.parent}})])
        self.assertEqual(len(replies[0]["tools"]),3)
        self.assertEqual([r["isError"] for r in replies[1:]], [True,True,True,False,False,False])
        self.wait_text("received remote message")
        self.assertNotIn("blocked", self.run_cli("read", self.parent)["text"])
        self.run_cli("stop",self.parent)
        self.run_cli("send",self.parent,"hello",success=False)


if __name__ == "__main__":
    unittest.main()
