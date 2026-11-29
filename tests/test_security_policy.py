"""Security policy as tests: these fail if a protection is removed. Run: python -m unittest -v"""
import re
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))


def workflow_steps(wf: dict):
    for job_name, job in (wf.get("jobs") or {}).items():
        for step in job.get("steps") or []:
            yield job_name, step


class Workflows(unittest.TestCase):
    def test_there_are_workflows(self):
        self.assertGreaterEqual(len(WORKFLOWS), 3)

    def test_every_third_party_action_is_pinned_to_a_commit(self):
        for f in WORKFLOWS:
            for ref in re.findall(r"uses:\s*(\S+)", f.read_text()):
                self.assertRegex(ref, r"@[0-9a-f]{40}$", f"{f.name}: {ref} is not pinned to a commit hash")

    def test_workflows_declare_read_only_default_permissions(self):
        for f in WORKFLOWS:
            wf = yaml.safe_load(f.read_text())
            self.assertEqual(wf.get("permissions"), {"contents": "read"}, f"{f.name}: top-level permissions must be contents: read")

    def test_no_untrusted_expression_is_pasted_into_a_shell_command(self):
        bad = re.compile(r"\$\{\{\s*(inputs\.|github\.event\.|github\.head_ref)")
        for f in WORKFLOWS:
            wf = yaml.safe_load(f.read_text())
            for job, step in workflow_steps(wf):
                self.assertIsNone(bad.search(step.get("run", "") or ""), f"{f.name}/{job}: input pasted into run:, pass it through env instead")

    def test_workflows_only_ever_point_at_the_paper_endpoint(self):
        for f in WORKFLOWS:
            for url in re.findall(r"ALPACA_BASE_URL:\s*(\S+)", f.read_text()):
                self.assertEqual(url, "https://paper-api.alpaca.markets", f.name)
            self.assertNotIn("https://api.alpaca.markets", f.read_text())


class Repository(unittest.TestCase):
    def test_dependencies_are_pinned_exactly(self):
        for line in (ROOT / "requirements.txt").read_text().split():
            self.assertRegex(line, r"^[A-Za-z0-9_.\-]+==[0-9][0-9A-Za-z.]*$", line)

    def test_env_file_is_ignored(self):
        self.assertIn(".env", (ROOT / ".gitignore").read_text().split())

    def test_no_secrets_in_tracked_files(self):
        try:
            files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("git not available")
        pattern = re.compile(rb"sk-ant-[A-Za-z0-9_-]{10,}|\bPK[A-Z0-9]{18,}\b|AKIA[0-9A-Z]{12,}|ghp_[A-Za-z0-9]{30,}|"
                             rb"github_pat_[A-Za-z0-9_]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
        for name in filter(None, files):
            path = ROOT / name
            if path.is_file() and path.suffix not in {".png"}:
                self.assertIsNone(pattern.search(path.read_bytes()), f"possible secret in {name}")


if __name__ == "__main__":
    unittest.main()
