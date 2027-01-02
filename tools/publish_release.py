"""Publish a signed OTA package as a GitHub Release so the firmware can update online.

The firmware's online updater (main/ota_online.c) lists
  https://api.github.com/repos/<owner>/<repo>/releases?per_page=5
and picks a non-draft, non-prerelease release whose tag looks like vX.Y.Z
(same major version as the running firmware) and that carries an asset named
exactly PrintBridge-vX.Y.Z.ota. Signed packages already embed the version, so
the tag and the asset name must both match CMakeLists.txt PROJECT_VER.

Usage:
  python tools/publish_release.py                # publish dist/PrintBridge-v<ver>.ota
  python tools/publish_release.py --dry-run      # show what would be published
  python tools/publish_release.py --notes-file notes.md
Token: $GITHUB_TOKEN / $GH_TOKEN, otherwise asked from git credential manager.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify_ota  # noqa: E402

API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"


def project_version():
    m = re.search(r'set\(PROJECT_VER "([0-9.]+)"\)', (ROOT / "CMakeLists.txt").read_text(encoding="utf-8"))
    if not m:
        raise SystemExit("PROJECT_VER not found in CMakeLists.txt")
    return m.group(1)


def changelog_notes(ver):
    p = ROOT / "CHANGELOG.md"
    if not p.is_file():
        return ""
    lines = p.read_text(encoding="utf-8").splitlines()
    out, inside = [], False
    for line in lines:
        if line.startswith("## "):
            inside = bool(re.match(r"##\s+%s(\D|$)" % re.escape(ver), line))
            continue
        if inside:
            out.append(line)
    return "\n".join(out).strip()


def git_origin_repo():
    try:
        url = subprocess.check_output(["git", "remote", "get-url", "origin"], cwd=ROOT, text=True).strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", url)
    return m.group(1) if m else None


def get_token():
    for key in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(key):
            return os.environ[key].strip()
    try:
        p = subprocess.run(["git", "credential", "fill"], cwd=ROOT, text=True,
                           input="protocol=https\nhost=github.com\n\n",
                           capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        p = None
    if p and p.returncode == 0:
        for line in p.stdout.splitlines():
            if line.startswith("password="):
                return line.split("=", 1)[1].strip()
    return None


def request(method, url, token, data=None, headers=None, timeout=120):
    h = {"Authorization": "Bearer " + token,
         "Accept": "application/vnd.github+json",
         "X-GitHub-Api-Version": "2022-11-28",
         "User-Agent": "PrintBridge-release-tool"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read()
            return r.status, json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        body = e.read()
        detail = body.decode("utf-8", "replace")[:400]
        raise SystemExit("GitHub API %s %s failed: HTTP %d %s" % (method, url, e.code, detail)) from None


def find_release(repo, tag, token):
    try:
        st, rel = request("GET", "%s/repos/%s/releases/tags/%s" % (API, repo, tag), token)
        return rel
    except SystemExit:
        return None


def public_check(repo, tag, ver, ota, tries=6):
    """Mimic the firmware's selection: public API, non-draft/prerelease, matching names.
    The unauthenticated endpoint can lag a few seconds behind a just-published release."""
    want_tag, want_asset = "v" + ver, "PrintBridge-v%s.ota" % ver
    asset_url = None
    for attempt in range(tries):
        req = urllib.request.Request("%s/repos/%s/releases?per_page=5" % (API, repo),
                                     headers={"Accept": "application/vnd.github+json",
                                              "User-Agent": "PrintBridge-release-tool"})
        with urllib.request.urlopen(req, timeout=60) as r:
            rels = json.loads(r.read())
        for rel in rels:
            if rel.get("draft") or rel.get("prerelease"):
                continue
            if rel.get("tag_name") != want_tag:
                continue
            for a in rel.get("assets", []):
                if a.get("name", "").lower() == want_asset.lower():
                    asset_url = a.get("browser_download_url")
                    break
            if asset_url:
                break
        if asset_url:
            break
        if attempt + 1 < tries:
            time.sleep(5)
    if not asset_url:
        raise SystemExit("public API check failed: no published release %s with asset %s" % (want_tag, want_asset))
    with urllib.request.urlopen(urllib.request.Request(asset_url, headers={"User-Agent": "PrintBridge-release-tool"}),
                                timeout=180) as r:
        downloaded = r.read()
    local = ota.read_bytes()
    if hashlib.sha256(downloaded).hexdigest() != hashlib.sha256(local).hexdigest():
        raise SystemExit("public download does not match local file")
    return asset_url, len(downloaded)


def main():
    ver = project_version()
    tag = "v" + ver
    ap = argparse.ArgumentParser(description="Publish the signed OTA package as a GitHub Release")
    ap.add_argument("--repo", default=git_origin_repo() or "Bet5521/ESP32-PrintBridge")
    ap.add_argument("--ota", type=Path, default=ROOT.parent / "dist" / ("PrintBridge-v%s.ota" % ver))
    ap.add_argument("--notes-file", type=Path, help="release notes (default: CHANGELOG section)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true", help="replace an existing release's asset and notes")
    a = ap.parse_args()

    ota = a.ota
    if not ota.is_file():
        raise SystemExit("signed package not found: %s (run tools/sign_ota.py first)" % ota)
    info = verify_ota.verify(ota)
    if info["version"] != ver:
        raise SystemExit("OTA version %s does not match CMakeLists PROJECT_VER %s" % (info["version"], ver))
    asset_name = "PrintBridge-v%s.ota" % ver
    if ota.name != asset_name:
        raise SystemExit("file name must be %s (got %s)" % (asset_name, ota.name))
    sha = info["sha256"]
    notes = (a.notes_file.read_text(encoding="utf-8") if a.notes_file else changelog_notes(ver)).strip()
    if not notes:
        notes = "Signed OTA package for V%s." % ver
    notes += ("\n\n**OTA 资产**：`%s`（ESP32-S3 设备网页「固件升级 → 在线更新」会自动匹配本 Release）\n\n"
              "- 工程名：`hpm1005mfplan`，版本：`V%s`\n- 文件大小：%d 字节\n- SHA256：`%s`\n"
              % (asset_name, ver, ota.stat().st_size, sha))

    print("repo   : %s" % a.repo)
    print("tag    : %s" % tag)
    print("asset  : %s (%d bytes)" % (asset_name, ota.stat().st_size))
    print("sha256 : %s" % sha)
    if a.dry_run:
        print("--- notes ---")
        print(notes)
        return

    token = get_token()
    if not token:
        raise SystemExit("no GitHub token: set GITHUB_TOKEN or log in with git credential manager")
    existing = find_release(a.repo, tag, token)
    if existing and not a.force:
        raise SystemExit("release %s already exists (%s). Re-run with --force to replace its asset/notes."
                         % (tag, existing.get("html_url")))
    if existing:
        rel = existing
        st, rel = request("PATCH", "%s/repos/%s/releases/%d" % (API, a.repo, rel["id"]), token,
                          data=json.dumps({"body": notes, "draft": True, "prerelease": False,
                                           "name": "PrintBridge %s" % tag}).encode("utf-8"),
                          headers={"Content-Type": "application/json"})
        for asset in existing.get("assets", []):
            if asset.get("name", "").lower() == asset_name.lower():
                request("DELETE", "%s/repos/%s/releases/assets/%d" % (API, a.repo, asset["id"]), token)
                print("removed old asset", asset["name"])
    else:
        payload = {"tag_name": tag, "target_commitish": "main", "name": "PrintBridge %s" % tag,
                   "body": notes, "draft": True, "prerelease": False, "make_latest": "true"}
        st, rel = request("POST", "%s/repos/%s/releases" % (API, a.repo), token,
                          data=json.dumps(payload).encode("utf-8"),
                          headers={"Content-Type": "application/json"})
    rid = rel["id"]
    upload_url = "%s/repos/%s/releases/%d/assets?name=%s" % (UPLOADS, a.repo, rid, asset_name)
    st, asset = request("POST", upload_url, token, data=ota.read_bytes(),
                        headers={"Content-Type": "application/octet-stream"}, timeout=600)
    print("uploaded asset id=%s size=%s" % (asset.get("id"), asset.get("size")))
    st, rel = request("PATCH", "%s/repos/%s/releases/%d" % (API, a.repo, rid), token,
                      data=json.dumps({"draft": False, "prerelease": False, "make_latest": "true"}).encode("utf-8"),
                      headers={"Content-Type": "application/json"})
    print("published:", rel.get("html_url"))
    url, size = public_check(a.repo, tag, ver, ota)
    print("public check OK: %s (%d bytes, sha256 matches)" % (url, size))
    print("设备端：网页「固件升级 → 立即检查」应显示 V%s 并在线升级。" % ver)


if __name__ == "__main__":
    main()
