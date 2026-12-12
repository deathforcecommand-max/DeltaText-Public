"""Exercise the guide's commands in a disposable repository, not the user's repo."""

import subprocess
import tempfile
import unittest
from pathlib import Path


class GitCheckpointGuideTests(unittest.TestCase):
    def test_checkpoint_branch_switch_and_single_file_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)

            def git(*arguments):
                result = subprocess.run([
                    "git", "-c", "user.name=DeltaText guide test",
                    "-c", "user.email=checkpoint-test@example.invalid",
                    "-c", "commit.gpgsign=false", *arguments,
                ], cwd=root, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()

            git("init", "-b", "main")
            source = root / "hello.dt"
            source.write_text("print 1.\n", encoding="utf-8")
            git("add", "--all")
            git("commit", "-m", "Initial version")
            first = git("rev-parse", "HEAD")
            source.write_text("print 2.\n", encoding="utf-8")
            git("add", "--all")
            git("commit", "-m", "Second version")
            git("switch", "-c", "inspect-initial", first)
            self.assertEqual(source.read_text(encoding="utf-8"), "print 1.\n")
            git("switch", "main")
            self.assertEqual(source.read_text(encoding="utf-8"), "print 2.\n")
            git("restore", "--source", first, "--", "hello.dt")
            self.assertEqual(source.read_text(encoding="utf-8"), "print 1.\n")
            self.assertIn("hello.dt", git("status", "--short"))
            git("add", "--all")
            git("commit", "-m", "Restore initial file")
            self.assertEqual(git("status", "--short"), "")
            self.assertEqual(git("remote", "-v"), "")


if __name__ == "__main__":
    unittest.main()
