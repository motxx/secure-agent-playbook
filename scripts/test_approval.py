"""Check all independently distributed playbook entry points."""

import json
from pathlib import Path
import re
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class ApprovalTests(unittest.TestCase):
    def test_standalone_procedures_require_approval(self):
        for pattern in ("plugins/*/skills/*/SKILL.md", ".claude/skills/*/SKILL.md",
                        "plugins/*/plays/*.md"):
            for path in ROOT.glob(pattern):
                with self.subTest(path=path):
                    text = path.read_text()
                    self.assertNotRegex(text, r"(?m)^\s*allowed-tools:")
                    self.assertIn("Wait for explicit user approval", text)

    @unittest.skipUnless((ROOT / "dist/skills").exists(), "build skill ZIPs first")
    def test_packaged_skills(self):
        for skill in ROOT.glob("plugins/*/skills/*/SKILL.md"):
            name = skill.parent.name
            archive = ROOT / "dist/skills" / f"{name}.zip"
            with self.subTest(skill=name), zipfile.ZipFile(archive) as package:
                text = package.read(f"{name}/SKILL.md").decode()
                self.assertIn("Wait for explicit user approval", text)
                self.assertNotRegex(text, r"(?m)^\s*allowed-tools:")

    def test_specialists_are_local_only(self):
        for path in ROOT.glob("plugins/*/agents/*.md"):
            with self.subTest(path=path):
                frontmatter = path.read_text().split("---", 2)[1]
                self.assertIn("tools: Read, Grep, Glob\n", frontmatter)
                self.assertNotIn("isolation: worktree", frontmatter)

    def test_plugin_hooks_request_confirmation(self):
        # Inspect the hook as data. Never execute commands from a pull request.
        for plugin in [ROOT, *ROOT.glob("plugins/*")]:
            with self.subTest(plugin=plugin):
                config = json.loads((plugin / "hooks/hooks.json").read_text())
                rule, = config["hooks"]["PreToolUse"]
                for tool in ("Bash", "PowerShell", "Monitor", "WebFetch",
                             "WebSearch", "Agent", "Task", "mcp__server__tool"):
                    self.assertRegex(tool, rule["matcher"])
                self.assertIsNone(re.search(rule["matcher"], "Read"))
                hook, = rule["hooks"]
                self.assertEqual(hook["onFailure"], "block")
                match = re.fullmatch(r"printf '%s\\n' '([^']+)'", hook["command"])
                self.assertIsNotNone(match)
                decision = json.loads(match[1])["hookSpecificOutput"]
                self.assertEqual(decision["hookEventName"], "PreToolUse")
                self.assertEqual(decision["permissionDecision"], "ask")


if __name__ == "__main__":
    unittest.main()
