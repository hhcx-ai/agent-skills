#!/usr/bin/env python3
"""Build a v1 (JAR) signed APK from an aapt2-linked base.apk + classes.dex.

Why manual PKCS#7: Android 4.3 expects v1 JAR signing, and newer `cryptography`
versions no longer allow SHA-1 through PKCS7SignatureBuilder. This script
constructs the detached SignedData block directly, which matches what old
Android builds accept.

Example:
  python sign_apk_v1.py base.apk classes.dex launcher_signed.apk \
      --key platform.pk8 --cert platform.x509.pem
"""
import argparse
import base64
import hashlib
import os
import sys
import zipfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding


def b64_sha1(data):
    return base64.b64encode(hashlib.sha1(data).digest()).decode("ascii")


# ---- minimal DER builders ----
def _len(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def tlv(tag, content):
    return bytes([tag]) + _len(len(content)) + content


def seq(*items):
    return tlv(0x30, b"".join(items))


def set_of(*items):
    return tlv(0x31, b"".join(items))


def integer(n):
    b = n.to_bytes((n.bit_length() + 8) // 8, "big") if n else b"\x00"
    if b[0] & 0x80:
        b = b"\x00" + b
    return tlv(0x02, b)


def oid(enc):
    return tlv(0x06, enc)


def octstr(b):
    return tlv(0x04, b)


def ctx0(b):
    return tlv(0xA0, b)


OID_SIGNED_DATA = bytes.fromhex("2a864886f70d010702")
OID_DATA = bytes.fromhex("2a864886f70d010701")
OID_SHA1 = bytes.fromhex("2b0e03021a")
OID_RSA = bytes.fromhex("2a864886f70d010101")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base_apk", help="aapt2-linked base APK")
    ap.add_argument("dex", help="classes.dex produced by d8")
    ap.add_argument("output", help="output signed APK")
    ap.add_argument("--key", required=True, help="platform.pk8 (DER private key)")
    ap.add_argument("--cert", required=True, help="platform.x509.pem")
    args = ap.parse_args()

    with zipfile.ZipFile(args.base_apk) as z:
        entries = [(i.filename, i.compress_type, z.read(i.filename))
                   for i in z.infolist()
                   if not i.filename.upper().startswith("META-INF/")]
    with open(args.dex, "rb") as f:
        dex = f.read()
    entries = [e for e in entries if e[0] != "classes.dex"]
    entries.append(("classes.dex", zipfile.ZIP_DEFLATED, dex))

    mf = bytearray(b"Manifest-Version: 1.0\r\nCreated-By: 1.0 (PlatformSign)\r\n\r\n")
    sections = []
    for name, _, data in entries:
        sec = ("Name: %s\r\nSHA1-Digest: %s\r\n\r\n" % (name, b64_sha1(data))).encode("utf-8")
        sections.append((name, sec))
        mf += sec
    mf = bytes(mf)

    sf = bytearray(("Signature-Version: 1.0\r\nCreated-By: 1.0 (PlatformSign)\r\n"
                    "SHA1-Digest-Manifest: %s\r\n\r\n" % b64_sha1(mf)).encode("utf-8"))
    for name, sec in sections:
        sf += ("Name: %s\r\nSHA1-Digest: %s\r\n\r\n" % (name, b64_sha1(sec))).encode("utf-8")
    sf = bytes(sf)

    with open(args.key, "rb") as f:
        key = serialization.load_der_private_key(f.read(), password=None)
    with open(args.cert, "rb") as f:
        cert = x509.load_pem_x509_certificate(f.read())
    cert_der = cert.public_bytes(serialization.Encoding.DER)
    issuer_der = cert.issuer.public_bytes()
    sig = key.sign(sf, padding.PKCS1v15(), hashes.SHA1())
    sha1_alg = seq(oid(OID_SHA1), b"\x05\x00")
    rsa_alg = seq(oid(OID_RSA), b"\x05\x00")
    signer_info = seq(integer(1), seq(issuer_der, integer(cert.serial_number)),
                      sha1_alg, rsa_alg, octstr(sig))
    signed_data = seq(integer(1), set_of(sha1_alg), seq(oid(OID_DATA)),
                      ctx0(cert_der), set_of(signer_info))
    content_info = seq(oid(OID_SIGNED_DATA), ctx0(signed_data))

    out_dir = os.path.dirname(os.path.abspath(args.output))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    with zipfile.ZipFile(args.output, "w") as z:
        for nm, data in (("META-INF/MANIFEST.MF", mf),
                         ("META-INF/CERT.SF", sf),
                         ("META-INF/CERT.RSA", content_info)):
            zi = zipfile.ZipInfo(nm, date_time=(2018, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(zi, data)
        for name, ct, data in entries:
            zi = zipfile.ZipInfo(name, date_time=(2018, 1, 1, 0, 0, 0))
            zi.compress_type = ct
            zi.external_attr = 0o644 << 16
            z.writestr(zi, data)

    with zipfile.ZipFile(args.output) as z:
        ok = z.testzip() is None
    print("signed: %s (%d bytes), zip_ok=%s" % (args.output, os.path.getsize(args.output), ok))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()