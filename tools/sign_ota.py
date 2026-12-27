"""One-shot signing helper for local releases.

Reads PROJECT_VER from CMakeLists.txt, signs build/hpm1005mfplan.bin with the
given private key and writes dist/PrintBridge-vX.Y.Z.ota, then verifies the
result against main/release.pem.
"""
import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import verify_ota  # noqa: E402


def main():
    ver = re.search(r'set\(PROJECT_VER "([0-9.]+)"\)',
                    (ROOT / "CMakeLists.txt").read_text()).group(1)
    ap = argparse.ArgumentParser(description="Sign the built firmware into an OTA package")
    ap.add_argument("--key", type=Path, default=ROOT.parent / "keys" / "printbridge-private.pem",
                    help="ECDSA P-256 private key (default: ../keys/printbridge-private.pem)")
    ap.add_argument("--app", type=Path, default=ROOT / "build" / "hpm1005mfplan.bin",
                    help="built application image (default: build/hpm1005mfplan.bin)")
    ap.add_argument("--out", type=Path, default=ROOT.parent / "dist",
                    help="output directory (default: ../dist)")
    a = ap.parse_args()

    if not a.key.is_file():
        raise SystemExit("Private key not found: %s (run tools/keygen.py first)" % a.key)
    if not a.app.is_file():
        raise SystemExit("Application image not found: %s (run idf.py build first)" % a.app)
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    target = out / ("PrintBridge-v%s.ota" % ver)
    subprocess.run([sys.executable, str(ROOT / "sign.py"), str(a.key), str(a.app), str(target)],
                   check=True)
    info = verify_ota.verify(target)
    print("Signed:", target)
    print("V%s  %d bytes app  OTA sha256=%s" %
          (info["version"], info["size"], info["sha256"]))
    print("Upload as a GitHub Release asset named PrintBridge-v%s.ota under tag v%s" %
          (ver, ver))


if __name__ == "__main__":
    main()
