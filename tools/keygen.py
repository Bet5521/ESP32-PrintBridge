"""Generate the ECDSA P-256 key pair used to sign PrintBridge OTA packages.

The private key must stay outside the source tree and must never be committed
or shared. Run once per key rotation; after replacing main/release.pem you
must rebuild and reflash over USB before the new key can be trusted by a board.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def openssl(*args):
    """Run openssl, falling back to the copy bundled with Git for Windows."""
    exe = shutil.which("openssl")
    if not exe:
        for cand in (r"C:\Program Files\Git\usr\bin\openssl.exe",
                     r"C:\Program Files\Git\mingw64\bin\openssl.exe"):
            if Path(cand).is_file():
                exe = cand
                break
    if not exe:
        raise SystemExit("openssl not found in PATH")
    return subprocess.run([exe, *args], check=True)


def main():
    ap = argparse.ArgumentParser(description="Create a new ECDSA P-256 signing key pair")
    ap.add_argument("--out", type=Path, default=ROOT.parent / "keys",
                    help="output directory outside the repository (default: ../keys)")
    ap.add_argument("--name", default="printbridge",
                    help="base name of the key files (default: printbridge)")
    ap.add_argument("--force", action="store_true", help="overwrite existing keys")
    ap.add_argument("--install-pub", action="store_true",
                    help="copy the new public key to main/release.pem for rebuilding")
    a = ap.parse_args()

    out = a.out.resolve()
    if out == ROOT or ROOT in out.parents:
        raise SystemExit("Refusing to write signing keys inside the repository")
    out.mkdir(parents=True, exist_ok=True)
    priv = out / (a.name + "-private.pem")
    pub = out / (a.name + "-public.pem")
    if (priv.exists() or pub.exists()) and not a.force:
        raise SystemExit("Key files already exist; pass --force to overwrite")

    openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(priv))
    openssl("ec", "-in", str(priv), "-pubout", "-out", str(pub))
    try:
        priv.chmod(0o600)
    except OSError:
        pass

    if a.install_pub:
        shutil.copyfile(pub, ROOT / "main" / "release.pem")
        print("Updated main/release.pem; rebuild and reflash over USB.")

    print("private key:", priv)
    print("public  key:", pub)
    print("Keep the private key private. Losing it means a board can only trust")
    print("a new key after one more wired reflash.")


if __name__ == "__main__":
    main()
