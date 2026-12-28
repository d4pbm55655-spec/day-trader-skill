"""The French SKILL.md files in fr/: same skills, same commands, working paths."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from _load import ROOT
from test_repo import SKILLS, frontmatter

FR = os.path.join(ROOT, "fr")
TOOL = re.compile(r"\$\{CLAUDE_SKILL_DIR\}/([\w.-]+)")


def commands(text):
    """The commands in the bash blocks, without their comments."""
    out = []
    for block in re.findall(r"^ *```bash\n(.*?)^ *```", text, re.S | re.M):
        for line in block.splitlines():
            line = re.sub(r"(^|\s+)#.*$", "", line).strip()
            if line:
                out.append(line)
    return out


class French(unittest.TestCase):
    def pair(self, skill):
        return (frontmatter(os.path.join(ROOT, skill, "SKILL.md")),
                frontmatter(os.path.join(FR, skill, "SKILL.md")))

    def test_all_eleven_and_only_the_text(self):
        self.assertEqual(sorted(os.listdir(FR)), sorted(SKILLS + ["README.md"]))
        for s in SKILLS:
            self.assertEqual(os.listdir(os.path.join(FR, s)), ["SKILL.md"], s)

    def test_frontmatter(self):
        for s in SKILLS:
            fm, _ = self.pair(s)[1]
            m = re.match(r"name: (\S+)\ndescription: >-\n((?:  \S.*\n)+)argument-hint: \"[^\"\n]+\"$", fm)
            self.assertIsNotNone(m, s)
            self.assertEqual(m.group(1), s)
            description = " ".join(m.group(2).split())
            self.assertGreater(len(description), 200, s)
            self.assertLessEqual(len(description), 1024, s)  # the limit for a skill description

    def test_same_commands_as_the_english(self):
        for s in SKILLS:
            (_, en), (_, fr) = self.pair(s)
            self.assertEqual(commands(fr), commands(en), s)
            self.assertTrue(commands(fr), s)

    def test_same_safety_rule(self):
        for s in SKILLS:
            _, fr = self.pair(s)[1]
            low = " ".join(fr.split())
            self.assertIn("pas un conseil financier", low, s)
            self.assertIn("« oui » explicite", low, s)

    def test_installed_as_documented_every_tool_runs(self):
        with tempfile.TemporaryDirectory() as home:
            for source in (ROOT, FR):  # the two cp commands of fr/README.md, in order
                for s in SKILLS:
                    shutil.copytree(os.path.join(source, s), os.path.join(home, s), dirs_exist_ok=True)
            for s in SKILLS:
                with open(os.path.join(home, s, "SKILL.md"), encoding="utf-8") as fh:
                    text = fh.read()
                self.assertIn("Répondez à l'utilisateur en français", text, s)
                tools = set(TOOL.findall(text))
                self.assertTrue(tools, s)
                for tool in tools:
                    run = subprocess.run([sys.executable, os.path.join(home, s, tool), "--help"],
                                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    self.assertEqual(run.returncode, 0, "%s/%s: %s" % (s, tool, run.stderr))


if __name__ == "__main__":
    unittest.main()
