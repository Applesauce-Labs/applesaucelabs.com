"""Sugarhouse build step. Only the board publishes the verified tag artifact."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPRedirectHandler, Request, urlopen
from zipfile import ZipFile

REPO = "Applesauce-Labs/applesaucelabs.com"
LIMIT = 100 * 1024 * 1024


def require(ok, message):
    if not ok:
        raise ValueError(message)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def reader(board):
    client = build_opener(NoRedirect)
    with client.open(board + "/api/app-token?owner=Applesauce-Labs", timeout=20) as response:
        token = json.load(response)["token"]
    require(token, "No Sugarhouse App token")

    def get(path):
        request = Request(f"https://api.github.com/repos/{REPO}/actions/{path}",
                          headers={"Authorization": "Bearer " + token})
        try:
            with client.open(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code != 302 or not path.endswith("/zip"):
                raise
            location = error.headers["Location"]
        # Never send the App credential to artifact storage.
        require(location.startswith("https://"), "Insecure artifact URL")
        with urlopen(location, timeout=90) as response:
            return response.read(LIMIT + 1)

    return get, token


def artifact(get, tag, sha):
    runs = get(f"workflows/publish.yml/runs?event=push&head_sha={sha}")["workflow_runs"]
    run = next((r for r in runs if r["head_branch"] == tag), None)
    require(run and run["head_sha"] == sha and run["conclusion"] == "success"
            and run["event"] == "push" and run["path"] == ".github/workflows/publish.yml",
            "No successful workflow for this tag and SHA")
    name = f"site-{sha}-{run['run_attempt']}"
    items = get(f"runs/{run['id']}/artifacts?name={name}")["artifacts"]
    require(len(items) == 1 and items[0]["name"] == name and not items[0]["expired"],
            "Expected one unexpired site artifact")
    item = items[0]
    data = get(f"artifacts/{item['id']}/zip")
    require(len(data) <= LIMIT and item["digest"] == "sha256:" + hashlib.sha256(data).hexdigest(),
            "Invalid artifact size or digest")
    return data


def unpack(data, root, sha):
    with ZipFile(io.BytesIO(data)) as archive:
        require(sum(f.file_size for f in archive.infolist()) <= LIMIT, "Oversized site")
        for f in archive.infolist():
            parts = f.filename.rstrip("/").split("/")
            mode = stat.S_IFMT(f.external_attr >> 16)
            require(all(p.lower() not in ("", ".", "..", ".git", ".github") for p in parts)
                    and "\\" not in f.filename and mode in (0, stat.S_IFREG, stat.S_IFDIR),
                    "Unsafe artifact entry")
            if not f.is_dir():
                destination = root.joinpath(*parts)
                destination.parent.mkdir(parents=True, exist_ok=True)
                with destination.open("xb") as out:
                    out.write(archive.read(f))
    require((root / "version.txt").read_bytes() == (sha + "\n").encode(), "Wrong release SHA")
    require((root / "CNAME").read_text().strip() == "applesaucelabs.com", "Wrong CNAME")
    require((root / ".nojekyll").is_file() and (root / "index.html").stat().st_size, "Incomplete site")


def publish(remote, token, tag, sha, data):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "site"
        root.mkdir()
        unpack(data, root, sha)
        auth = base64.b64encode(f"x-access-token:{token}".encode()).decode()

        def git(*args, network=False):
            env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
            if network:
                env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.https://github.com/.extraheader",
                           GIT_CONFIG_VALUE_0="Authorization: Basic " + auth)
            return subprocess.check_output(["git", *args], cwd=root, env=env, text=True).strip()

        git("init", "-q")
        git("fetch", "-q", "--depth=1", "--no-tags", remote, "refs/heads/main:refs/remotes/origin/main",
            "refs/heads/gh-pages:refs/remotes/origin/gh-pages", f"refs/tags/{tag}:refs/tags/{tag}",
            network=True)
        require(git("rev-parse", "origin/main") == sha == git("rev-parse", tag + "^{commit}"),
                "Tag or main no longer matches release")
        git("add", "-f", ".")
        tree = git("write-tree")
        if tree == git("rev-parse", "origin/gh-pages^{tree}"):
            print("Already published", sha)
            return
        commit = git("-c", "user.name=Sugarhouse", "-c", "user.email=sugarhouse@users.noreply.github.com",
                     "commit-tree", tree, "-p", "origin/gh-pages", "-m", f"Publish {tag} ({sha})")
        git("push", remote, commit + ":refs/heads/gh-pages", network=True)
        print("Published", sha, "as", commit)


if __name__ == "__main__":
    require(os.environ["SUGARHOUSE_REPOSITORY"] == REPO, "Unexpected repository")
    sha = os.environ["SUGARHOUSE_RELEASE_SHA"]
    tag = "v" + os.environ["SUGARHOUSE_VERSION"].removeprefix("v")
    require(re.fullmatch("[0-9a-f]{40}", sha) and re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag),
            "Invalid release")
    get, token = reader(os.environ["SUGARHOUSE_URL"].rstrip("/"))
    publish(f"https://github.com/{REPO}.git", token, tag, sha, artifact(get, tag, sha))
