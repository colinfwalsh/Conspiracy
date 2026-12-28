"""Exercise the actual CLI, Git, PTYs and tmux without provider accounts or a GPU."""
import concurrent.futures
import http.server
import json
import threading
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
            "XDG_CONFIG_HOME": str(root / "config"), "CONSPIRACY_OLLAMA_PORT":"1",
            "XDG_STATE_HOME": str(root / "state"), "XDG_DATA_HOME": str(root / "data"),
            "PATH": f"{root}/bin:/usr/bin", "CODEX_HOME": str(root / ".codex"),
            "LC_ALL": "C", "SHELL": "/bin/bash",
        }
        for k in list(self.env):
            if (k.startswith("CONSPIRACY_") and k != "CONSPIRACY_OLLAMA_PORT") or k in ("TMUX", "TMUX_PANE"):
                del self.env[k]
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.com",
                 "commit", "--allow-empty", "-qm", "base")
        self.router = root / "data/conspiracy/laya-env/bin/python"
        script(self.router, 'case "$3" in *trivial*) echo fast;; *design*) echo deep;; *) echo standard;; esac\n')
        for agent in ("claude","codex","agy","pi","opencode","ollama"):
            script(root / "bin" / agent, r'''
printf 'ready %s %s\n' "$CONSPIRACY_ROLE" "$CONSPIRACY_ID"
if [[ "$CONSPIRACY_ROLE" = worker ]]; then
    echo "$PWD"
    echo "$CODEX_HOME" > account
    echo "${OPENCODE_CONFIG_CONTENT:-}" > opencode-config
    echo 1 >> attempts
    if [[ "$*" == *retryme* && "$*" != *astra* ]]; then exit 1; fi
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

    def test_command_name(self):
        self.assertEqual(CLI.name, "conspire")
        help_text = subprocess.check_output([CLI, "--help"], env=self.env, text=True)
        self.assertIn("Usage: conspire ", help_text)
        self.assertIn("conspire --help", self.run_cli("unknown", success=False))
        desktop = Path(__file__).resolve().parents[1] / "share/conspiracy.desktop"
        self.assertIn("Exec=conspire open %f", desktop.read_text().splitlines())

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

    def test_worktree_names_and_errors(self):
        row = self.run_cli("new", "  feature/Search   improvements  ")
        self.assertEqual(row["branch"], "feature/Search-improvements")
        self.assertIn("already exists", self.run_cli("new","feature/Search improvements",success=False))
        for name in ("fix:parser", "test..branch", "test/", "foo//bar", "ref@{1}", "feature?"):
            message = self.run_cli("new", name, success=False)
            self.assertIn("Invalid Git branch", message)
            self.assertIn("feature/search", message)
            self.assertNotIn("code(1)", message)
        manifest = self.base / "names.json"
        manifest.write_text(json.dumps([{"branch":name, "task":"work"} for name in ("new job","new-job")]))
        self.assertIn("Conflicting branches", self.run_cli("batch",manifest,success=False))
        self.assertEqual(len(self.run_cli("list")["trees"]), 2)
        empty = self.base / "unborn"
        self.git("init", "-q", str(empty))
        self.assertIn("first commit",self.run_cli("new","test",repo=empty,success=False))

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

    def test_directories(self):
        for folder in (self.base / "notes #1;", self.repo / "subdirectory"):
            folder.mkdir()
            snapshot = self.run_cli("list", repo=folder)
            self.assertEqual(snapshot["gitdir"], "")
            row, = snapshot["trees"]
            self.assertTrue(row["folder"])
            self.assertEqual(row["path"], str(folder))
            self.run_cli("start", row["id"], "agy", repo=folder)
            self.assertEqual(self.run_cli("list", repo=folder)["trees"][0]["agent"], "agy")
            self.run_cli("stop", row["id"], repo=folder)
            self.run_cli("new", "branch", repo=folder, success=False)
            self.run_cli("changes", repo=folder, success=False)
            prompt = "- Edit README.md\n- Test src/main.py"
            plan = self.run_cli("route", prompt, repo=folder)
            self.assertEqual(plan["context"]["parts"], [])
            job, = self.run_cli("dispatch", "here", prompt, "codex", repo=folder)
            report = self.run_cli("wait", job["id"], "5", repo=folder)
            self.assertEqual(report["tree"]["state"], "done")
            self.assertIn("--skip-git-repo-check", (folder/"invocation").read_text())
            self.assertFalse((folder / ".git").exists())
            self.run_cli("stop", job["id"], repo=folder)
        self.run_cli("list", repo=self.repo / "absent", success=False)
        self.run_cli("list", repo=folder / "invocation", success=False)

    def test_harness_profiles(self):
        config = self.base / "config/conspiracy/providers.json"
        config.parent.mkdir(parents=True)
        profile = {"name": "deepseek", "harness": "opencode", "usage": "deepseek",
                   "fast": "deepseek/small", "standard": "deepseek/default", "deep": "deepseek/large"}
        config.write_text(json.dumps([profile]))
        names = {p["name"] for p in self.run_cli("providers")}
        self.assertTrue({"agy","claude","pi","codex","ollama","opencode","deepseek"} <= names)
        self.env["CONSPIRACY_AUTO"] = "deepseek"
        self.assertEqual(self.run_cli("route","task")["model"],"deepseek/default")
        for agent,flags in [("antigravity",["--mode","accept-edits","--disable-slash-commands","--model",
                                            "gemini-4-neon-medium","--print"]),
                           ("pi",["--print","--no-session","--model","anthropic/claude-sonnet-4-6","--"]),
                           ("deepseek",["run","--model","deepseek/default","--"])]:
            prompt = "$(touch injected);"
            job = self.run_cli("spawn", agent, prompt, agent)
            self.assertEqual(self.run_cli("wait", job["id"], "5")["tree"]["state"], "done")
            self.assertEqual((Path(job["path"])/"invocation").read_text().strip().splitlines(),
                             flags + (["Task:"] if agent=="pi" else []) + [prompt])
            self.assertFalse((Path(job["path"])/"injected").exists())
        config.write_text(json.dumps([{**profile, "harness":"bash"}]))
        self.run_cli("route","task","deepseek",success=False)

    def test_fit_limits_and_context(self):
        script(self.router, '''case "$3" in
          *tests*) echo '{"category":"testing","tier":"standard"}';;
          *design*) echo '{"category":"design","tier":"deep"}';;
          *) echo '{"category":"coding","tier":"fast"}';;
        esac\n''')
        self.assertEqual(self.run_cli("route","tests")["agent"],"agy")
        self.assertEqual(self.run_cli("route","design")["agent"],"claude")
        for filename in ("parser.py","utils.py","other.py","constants.py"):
            (self.repo / filename).write_text("import os\n")
        (self.repo / "pyproject.toml").write_text("")
        plan = self.run_cli("route","edit parser.py utils.py other.py constants.py")
        self.assertEqual(plan["tier"], "deep")
        self.assertEqual(plan["context"]["imports"], 4)
        self.assertEqual(plan["context"]["manifests"], ["pyproject.toml"])
        self.assertEqual(plan["agent"], "codex")
        cache = self.base / "state/omarchy/agents/usage/agy.json"
        cache.parent.mkdir(parents=True)
        limits = {"limits":[{"percent":.98}],"limitsFetchedAt":int(time.time()*1000)}
        cache.write_text(json.dumps(limits))
        plan = self.run_cli("route","tests")
        self.assertEqual(plan["agent"],"codex")
        self.assertEqual(next(c for c in plan["candidates"] if c["agent"]=="agy")["used"],98)
        self.assertEqual(self.run_cli("route","tests","agy")["agent"],"agy")
        for patch in ({"limitsStale":True},{"limitsFetchedAt":1234},
                      {"limits":[{"percent":.98,"resetsAt":"2020-01-01T00:00:00+00:00"}]}):
            cache.write_text(json.dumps({**limits,**patch}))
            self.assertEqual(self.run_cli("route","tests")["agent"],"agy")

    def test_account_scope(self):
        config = self.base / "config/conspiracy/providers.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps([{"name":"second","harness":"codex","account":"acct2",
                                       "automatic":True,"fast":"s","standard":"m","deep":"l"}]))
        registry = self.base / "state/omarchy/agents/accounts/codex.json"
        registry.parent.mkdir(parents=True)
        registry.write_text("{}")
        home = str(self.base / "another account")
        data = [{"threshold":90,"accounts":[{"id":key,"home":path,"active":active,"signedIn":True,
                                              "limits":[{"percent":fraction}]} for key,path,active,fraction in
                                             [("main","",True,.91),("acct2",home,False,.05)]]}]
        script(self.base / "bin/omarchy-agent-account-list", "echo '"+json.dumps(data)+"'\n")
        self.assertEqual(self.run_cli("route","write docs")["agent"],"second")
        job = self.run_cli("spawn","account","write docs")
        self.assertEqual(self.run_cli("wait",job["id"],"5")["tree"]["state"],"done")
        self.assertEqual((Path(job["path"])/"account").read_text().strip(),home)
        self.assertEqual(registry.read_text(),"{}")

    def test_history_and_one_retry(self):
        self.env["CONSPIRACY_AUTO"]="codex,claude"
        job = self.run_cli("spawn","adaptive","retryme")
        report = self.run_cli("wait",job["id"],"5")
        self.assertEqual((report["tree"]["state"],report["tree"]["attempt"],report["tree"]["tier"]),
                         ("done","2","deep"))
        self.assertEqual((Path(job["path"])/"attempts").read_text().splitlines(),["1","1"])
        self.assertIn("retrying once",report["text"])
        learned = self.run_cli("route","another task")
        self.assertEqual(learned["agent"],"claude")
        self.assertEqual(learned["candidates"][0]["failed"],1)
        self.assertEqual(self.run_cli("route","design")["agent"],"codex")
        self.env["CONSPIRACY_RETRY"]="0"
        job = self.run_cli("spawn","single","failme","claude")
        self.assertEqual(self.run_cli("wait",job["id"],"5")["tree"]["attempt"],"1")
        self.assertNotIn("retryme",str([file.read_text() for file in (self.base/"state/conspiracy/history").glob("*.json")]))

    def quota_tools(self, body):
        self.env["CONSPIRACY_AUTO"] = "codex,claude"
        script(self.base / "bin/codex", body)
        script(self.base / "bin/claude", r'''
printf '%s\n' "$@" > continuation
printf 'replacement ready\n'
if [[ "$CONSPIRACY_ROLE" = parent ]]; then
    while IFS= read -r text; do echo "received $text"; done
fi
''')

    def test_handoff_preserves_work_and_cools_provider(self):
        self.quota_tools(r'''
echo 'Started the parser. Tests are pending.'
echo 'API_KEY=do-not-transfer-this'
echo 'important user work' > progress.md
printf '\033[31mERROR: You have hit your usage limit. Try again later.\033[0m\n' >&2
exit 1
''')
        offer = self.run_cli("route","finish parser")
        self.assertEqual(offer["fallbacks"],["claude"])
        job = self.run_cli("spawn","switch","finish parser","auto:codex")
        result = self.run_cli("wait",job["id"],"8")
        tree = result["tree"]
        self.assertEqual((tree["state"],tree["agent"],tree["attempt"]),("done","claude","2"),result)
        self.assertEqual((tree["previous"],tree["handoff"],tree["tier"]),("codex","extract","standard"))
        self.assertEqual(tree["path"],job["path"])
        folder = Path(job["path"])
        self.assertEqual((folder / "progress.md").read_text().strip(), "important user work")
        prompt = (folder / "continuation").read_text()
        self.assertIn("finish parser",prompt)
        self.assertIn("Tests are pending",prompt)
        self.assertIn("progress.md",prompt)
        self.assertNotIn("do-not-transfer",prompt)
        self.assertNotIn("retrying once",result["text"])
        routed = self.run_cli("route","next job")
        self.assertEqual(routed["agent"],"claude")
        self.assertEqual(routed["candidates"][0]["excluded"],"Recent usage limit")
        self.assertEqual(routed["candidates"][0]["failed"],0)
        self.assertEqual(self.run_cli("route","next job","codex")["agent"],"codex")

    def test_limit_respects_pins_and_disable_switch(self):
        self.quota_tools("echo 'API Error: 429 Too Many Requests' >&2\nexit 1\n")
        for branch,agent in [("pinned","codex"),("disabled","auto")]:
            if branch=="disabled":
                self.env.update(CONSPIRACY_FAILOVER="0", CONSPIRACY_AUTO="codex,claude")
                for marker in (self.base/"state/conspiracy/limits").glob("*"):
                    os.utime(marker, (0, 0))
            job = self.run_cli("spawn",branch,"test",agent)
            report = self.run_cli("wait",job["id"],"5")
            tree = report["tree"]
            self.assertEqual((tree["state"],tree["agent"],tree["attempt"]),("failed","codex","1"),report)
            self.assertFalse((Path(job["path"])/"continuation").exists())

    def test_interactive_limit_while_provider_stays_open(self):
        self.quota_tools(r'''
echo 'ready parent'
read -r text
echo "Requested work: $text"
echo "You've hit your limit · resets 5pm"
while IFS= read -r line; do echo "stuck $line"; done
''')
        self.run_cli("start",self.parent,"auto")
        self.wait_text("ready parent")
        self.run_cli("send",self.parent,"finish the parser")
        self.wait_text("replacement ready")
        row = self.run_cli("list")["trees"][0]
        self.assertEqual((row["role"],row["state"],row["agent"],row["previous"]),("parent","running","claude","codex"))
        self.assertIn("finish the parser",(self.repo / "continuation").read_text())
        self.run_cli("send",self.parent,"follow-up")
        self.wait_text("received follow-up")
        self.run_cli("stop",self.parent)

    def test_blocked_parent_remains_usable_without_an_eligible_replacement(self):
        self.quota_tools(r'''
echo "■ You've hit your usage limit. Upgrade or try again tomorrow."
while IFS= read -r line; do echo "still here $line"; done
''')
        cache = self.base/"state/omarchy/agents/usage"
        cache.mkdir(parents=True)
        (cache/"claude.json").write_text('{"ready":false}')
        self.run_cli("start",self.parent,"auto")
        self.wait_text("no other eligible provider")
        self.run_cli("send",self.parent,"check")
        self.wait_text("still here check")
        self.assertFalse((self.repo / "continuation").exists())

    def test_no_handoff_for_unrelated_output(self):
        self.quota_tools(r'''
echo 'Document how to handle HTTP 429 and rate limits.'
echo '❯ You have hit your usage limit. Try again later.'
echo '{"code":"insufficient_quota"}'
echo 'Usage limit reached'
echo 'complete'
''')
        job = self.run_cli("work",self.parent,"write a guide")
        report = self.run_cli("wait",job["id"],"5")
        self.assertEqual(report["tree"]["agent"],"codex")
        self.assertEqual(report["tree"]["state"],"done")
        self.assertFalse((self.repo / "continuation").exists())

    def test_recheck_full_quota_and_model_override_on_existing_server(self):
        self.quota_tools(r'''
echo "{\"limits\":[{\"percent\":1}],\"limitsFetchedAt\":$(date +%s000)}" > "$XDG_STATE_HOME/omarchy/agents/usage/codex.json"
exit 1
''')
        (self.base/"state/omarchy/agents/usage").mkdir(parents=True)
        self.run_cli("start", self.parent, "pi")
        self.env["CONSPIRACY_CLAUDE_STANDARD"] = "override-for-fallback"
        job = self.run_cli("spawn", "full", "finish task", "auto:codex")
        report = self.run_cli("wait",job["id"],"8")
        tree = report["tree"]
        self.assertEqual((tree["previous"],tree["agent"],tree["model"]),
                         ("codex","claude","override-for-fallback"), report)

    def test_stale_quota_ignored_on_failure(self):
        self.quota_tools(r'''
echo '{"limits":[{"percent":1}],"limitsFetchedAt":1234}' > "$XDG_STATE_HOME/omarchy/agents/usage/codex.json"
exit 1
''')
        (self.base/"state/omarchy/agents/usage").mkdir(parents=True)
        job = self.run_cli("work",self.parent,"design tests","auto:codex")
        report = self.run_cli("wait",job["id"],"5")
        self.assertEqual((report["tree"]["state"],report["tree"]["agent"]),("failed","codex"),report)
        self.assertFalse((self.repo / "continuation").exists())

    def test_multiple_limits_never_loop(self):
        self.quota_tools('echo "Usage limit reached" >&2\nexit 1\n')
        script(self.base/"bin/claude", 'echo "Quota exceeded" >&2\nexit 1\n')
        job = self.run_cli("spawn","blocked","finish task")
        result = self.run_cli("wait",job["id"],"8")
        tree = result["tree"]
        self.assertEqual((tree["state"],tree["agent"],tree["attempt"]),("failed","claude","2"),result)

    def test_handoff_skips_aliases_and_stops_after_two_switches(self):
        self.quota_tools('echo "Quota exceeded" >&2\nexit 1\n')
        self.env["CONSPIRACY_AUTO"] = "codex,second,claude,agy,pi"
        config = self.base/"config/conspiracy/providers.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps([dict(name="second",harness="codex",fast="a",standard="b",deep="c")]))
        self.assertNotIn("second",self.run_cli("route","finish task","auto:codex")["fallbacks"])
        script(self.base/"bin/claude", 'echo "Claude usage limit reached" >&2\nexit 1\n')
        script(self.base/"bin/agy", 'echo "You have exhausted your capacity on this model" >&2\nexit 1\n')
        job = self.run_cli("work",self.parent,"finish task","auto:codex")
        report = self.run_cli("wait",job["id"],"8")
        tree = report["tree"]
        self.assertEqual((tree["state"],tree["agent"],tree["attempt"]),("failed","agy","3"),report)

    def test_local_summary_and_rechecked_limits(self):
        prompts = []
        class Local(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.respond({"models":[{"name":"qwen4:latest"}]})

            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/api/show":
                    self.respond({"capabilities":["completion","tools"]})
                elif self.path == "/api/generate":
                    prompts.append(data)
                    self.respond({"response":"Local summary: parser ready, verify encoding."})
                else:
                    self.send_error(404)

            def respond(self, data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

        server = http.server.ThreadingHTTPServer(("127.0.0.1",0), Local)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.env["CONSPIRACY_OLLAMA_PORT"] = str(server.server_port)
        self.quota_tools(r'''
echo 'Read the parser, encoding tests next.'
echo 'Authorization: Bearer never-forward'
echo '{"limits":[{"percent":1}]}' > "$XDG_STATE_HOME/omarchy/agents/usage/claude.json"
echo '{"error":{"code":"insufficient_quota"}}' >&2
exit 1
''')
        self.env["CONSPIRACY_AUTO"] = "codex,claude,agy"
        (self.base/"state/omarchy/agents/usage").mkdir(parents=True)
        script(self.base/"bin/agy", 'printf "%s\\n" "$@" > next-agent\n')
        job = self.run_cli("work",self.parent,"verify the parser")
        report = self.run_cli("wait",job["id"],"8")
        self.assertEqual((report["tree"]["agent"],report["tree"]["handoff"]),("agy","ollama"),report)
        self.assertEqual(len(prompts),1)
        self.assertEqual(prompts[0]["model"],"qwen4:latest")
        self.assertIn("encoding tests",prompts[0]["prompt"])
        self.assertNotIn("never-forward",prompts[0]["prompt"])
        result = (self.repo / "next-agent").read_text()
        self.assertIn("Local summary: parser ready",result)
        self.assertIn("verify the parser",result)
        self.assertNotIn("never-forward",result)
        self.assertFalse((self.repo / "continuation").exists())

    def test_failure_can_handoff_after_tier_retry(self):
        self.quota_tools(r'''
if [[ "$*" != *astra* ]]; then exit 7; fi
echo 'You have exceeded your current quota.' >&2
exit 1
''')
        self.env["CONSPIRACY_SUMMARY_MODEL"] = "unavailable"
        job = self.run_cli("work",self.parent,"implement parser")
        report = self.run_cli("wait",job["id"],"8")
        self.assertEqual((report["tree"]["model"],report["tree"]["attempt"]),("opus","3"),report)
        self.assertEqual(report["tree"]["handoff"],"extract")

    def test_cancel_does_not_handoff(self):
        self.quota_tools('echo "Rate limit exceeded"\nexit 130\n')
        job = self.run_cli("work",self.parent,"test")
        report = self.run_cli("wait",job["id"],"5")
        self.assertEqual((report["tree"]["exit"],report["tree"]["attempt"]),("130","1"),report)
        self.assertFalse((self.repo / "continuation").exists())

    def test_local_ollama(self):
        class Ollama(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                self.respond({"models":[{"name":name} for name in
                                        ["qwen4:cloud", "alias:latest", "text:latest", "qwen4:latest"]]})

            def do_POST(self):
                tag = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["model"]
                self.respond({"capabilities":[] if tag=="text:latest" else ["tools"],
                              "remote_host":"example.org" if tag=="alias:latest" else ""})

            def respond(self, data):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(data).encode())

        server = http.server.ThreadingHTTPServer(("127.0.0.1",0), Ollama)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.env["CONSPIRACY_OLLAMA_PORT"] = str(server.server_port)
        self.env["CONSPIRACY_OLLAMA_FAST"] = "qwen4"
        fast = self.run_cli("route","trivial change")
        self.assertEqual((fast["agent"],fast["harness"],fast["model"],fast["retry"]),
                         ("ollama","opencode","ollama/qwen4:latest",""))
        self.assertEqual(self.run_cli("route","design complex")["agent"],"codex")
        job = self.run_cli("spawn","offline","failme","ollama")
        report = self.run_cli("wait",job["id"],"5")
        self.assertEqual((report["tree"]["attempt"],report["tree"]["exit"]),("1","7"))
        folder = Path(job["path"])
        self.assertEqual((folder/"invocation").read_text().strip().splitlines(),
                         ["run","--standalone","--model","ollama/qwen4:latest","--","failme"])
        config = json.loads((folder/"opencode-config").read_text())
        self.assertEqual(config["enabled_providers"],["ollama"])
        self.assertEqual(config["provider"]["ollama"]["options"]["baseURL"],
                         f"http://127.0.0.1:{server.server_port}/v1")
        for bad in ("missing","qwen4:cloud","alias","text"):
            self.env["CONSPIRACY_OLLAMA_FAST"] = bad
            self.run_cli("route","trivial change","ollama",success=False)
        self.env["CONSPIRACY_OLLAMA_PORT"] = "1"
        self.run_cli("route","trivial change","ollama",success=False)

    def test_parallel_plan(self):
        task = "- Document README.md\n- Add tests in test_parser.py"
        self.assertEqual(len(self.run_cli("route",task)["context"]["parts"]),2)
        for dependent in ("- Edit x.py\n- Test x.py", "- Update x.py\n- Then test y.py",
                          "Shared instruction\n"+task,"- Add a test\n- Change the parser"):
            self.assertEqual(self.run_cli("route",dependent)["context"]["parts"],[])
        a,b = self.run_cli("dispatch","series",task)
        self.assertEqual([a["branch"],b["branch"]],["series-1","series-2"])
        self.assertEqual(a["head"],b["head"])
        for job in [a,b]:
            self.assertEqual(self.run_cli("wait",job["id"],"5")["tree"]["state"],"done")
        self.assertNotIn("test_parser.py",(Path(a["path"])/"invocation").read_text())
        self.assertNotIn("README.md",(Path(b["path"])/"invocation").read_text())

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
