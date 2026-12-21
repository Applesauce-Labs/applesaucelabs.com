import hashlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile

from publish import artifact, publish, unpack


def site(sha, extra=None):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, value in {"index.html": "home", "version.txt": sha + "\n",
                            ".nojekyll": "", "CNAME": "applesaucelabs.com", **(extra or {})}.items():
            archive.writestr(name, value)
    return buffer.getvalue()


class Publication(unittest.TestCase):
    def test_metadata(self):
        sha = "a" * 40
        data = site(sha)
        run = dict(id=9, head_branch="v1.0.0", head_sha=sha, event="push", conclusion="success",
                   path=".github/workflows/publish.yml", run_attempt=2)
        item = dict(id=3, name=f"site-{sha}-2", expired=False,
                    digest="sha256:" + hashlib.sha256(data).hexdigest())
        get = {f"workflows/publish.yml/runs?event=push&head_sha={sha}": {"workflow_runs": [run]},
               f"runs/9/artifacts?name=site-{sha}-2": {"artifacts": [item]},
               "artifacts/3/zip": data}.__getitem__
        self.assertEqual(artifact(get, "v1.0.0", sha), data)
        with self.assertRaisesRegex(ValueError, "workflow"):
            artifact(get, "v2.0.0", sha)
        item["digest"] = "bad"
        with self.assertRaisesRegex(ValueError, "digest"):
            artifact(get, "v1.0.0", sha)

    def test_invalid_site(self):
        for path in ["../escape", ".git/config", "CNAME", "version.txt"]:
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                unpack(site("abc", {path: "wrong"}), Path(tmp) / "site", "abc")

    def test_local_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            def git(*args):
                return subprocess.check_output(["git", *args], cwd=tmp, text=True).strip()

            git("init", "-q", "-b", "main")
            git("-c", "user.name=test", "-c", "user.email=test@example.org",
                "commit", "--allow-empty", "-m", "source")
            git("branch", "gh-pages")
            git("tag", "v1.0.0")
            sha = git("rev-parse", "HEAD")
            data = site(sha)
            publish(tmp, "", "v1.0.0", sha, data)
            first = git("rev-parse", "gh-pages")
            self.assertEqual(git("rev-parse", "gh-pages^"), sha)
            self.assertEqual(git("show", "gh-pages:version.txt"), sha)
            self.assertEqual(git("show", "gh-pages:CNAME"), "applesaucelabs.com")
            publish(tmp, "", "v1.0.0", sha, data)
            with self.assertRaisesRegex(ValueError, "no longer matches"):
                publish(tmp, "", "v1.0.0", "0" * 40, site("0" * 40))
            self.assertEqual(git("rev-parse", "gh-pages"), first)


if __name__ == "__main__":
    unittest.main()
