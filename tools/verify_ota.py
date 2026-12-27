"""Verify a PrintBridge PB23OTA1 package the same way the firmware does.

Checks: 128-byte envelope, length, SHA-256 digest, ECDSA P-256 signature against
main/release.pem, ESP32-S3 app image magic, project name and version.
"""
import argparse
import hashlib
import struct
import sys
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

ROOT = Path(__file__).resolve().parents[1]
MAGIC = b"PB23OTA1"
PROJECT = b"hpm1005mfplan"
APP_MAGIC = 0xE9
CHIP_ESP32S3 = 9


def parse_version(text):
    text = text.strip().lstrip("vV")
    parts = text.split(".")
    if len(parts) != 3 or not all(p.isdigit() for p in parts):
        raise ValueError("version must look like X.Y.Z: %r" % text)
    return tuple(int(p) for p in parts)


def verify(path, pubkey_path=None, expect_project=PROJECT, min_version=None):
    data = Path(path).read_bytes()
    if len(data) < 128 + 1024:
        raise ValueError("package too short")
    magic, length, digest, siglen, sig = struct.unpack("<8sI32sB72s11x", data[:128])
    app = data[128:]
    if magic != MAGIC:
        raise ValueError("bad envelope magic")
    if length != len(app):
        raise ValueError("length mismatch: header %d vs payload %d" % (length, len(app)))
    if len(app) > 0x3F0000:
        raise ValueError("application image too large")
    if app[0] != APP_MAGIC or app[12:14] != struct.pack("<H", CHIP_ESP32S3):
        raise ValueError("not an ESP32-S3 application image")
    if hashlib.sha256(app).digest() != digest:
        raise ValueError("SHA-256 mismatch")

    pub = serialization.load_pem_public_key(
        (Path(pubkey_path) if pubkey_path else ROOT / "main" / "release.pem").read_bytes())
    if not isinstance(pub, ec.EllipticCurvePublicKey) or siglen < 8 or siglen > 72:
        raise ValueError("unexpected signature parameters")
    try:
        # sign.py signs the raw app image (ECDSA over SHA-256(app)); the header
        # digest is checked separately above, matching firmware authorized().
        pub.verify(sig[:siglen], app, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        raise ValueError("signature does not match main/release.pem")

    name = app[80:112].split(b"\0")[0]
    version_text = app[48:80].split(b"\0")[0].decode("ascii", "replace")
    if name != expect_project:
        raise ValueError("project mismatch: %r (expected %r)" % (name, expect_project))
    version = parse_version(version_text)
    if min_version and version <= parse_version(min_version):
        raise ValueError("version %s is not newer than %s" % (version_text, min_version))
    return {"version": version_text, "project": name.decode(), "size": len(app),
            "sha256": hashlib.sha256(data).hexdigest(), "digest": digest.hex()}


def main():
    ap = argparse.ArgumentParser(description="Verify a PrintBridge .ota package")
    ap.add_argument("ota", type=Path)
    ap.add_argument("--pub", type=Path, help="public key (default: main/release.pem)")
    ap.add_argument("--min-version", help="require the OTA version to be newer than this")
    a = ap.parse_args()
    try:
        info = verify(a.ota, a.pub, min_version=a.min_version)
    except (ValueError, InvalidSignature) as exc:
        print("OTA FAIL:", exc)
        return 1
    print("OTA OK: V%s project=%s app=%d bytes sha256=%s" %
          (info["version"], info["project"], info["size"], info["sha256"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
