"""The little RSA that certificate requests need, in plain Python (no OpenSSL program required).

Keys are written as PKCS#1 PEM (Python's ssl module loads them); signatures are RS256
(PKCS#1 v1.5, SHA-256); csr() builds a PKCS#10 request with one DNS name.
Used only to make keys on this PC and sign with them: nothing secret leaves the machine.
"""

import base64
import hashlib
import secrets

E = 65537
_SMALL = [p for p in range(3, 2000, 2) if all(p % q for q in range(3, int(p ** 0.5) + 1, 2))]


def _probable_prime(n, rounds=40):
    if any(n % p == 0 for p in _SMALL):
        return n in _SMALL
    d, r = n - 1, 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for _ in range(rounds):
        x = pow(secrets.randbelow(n - 3) + 2, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(bits):
    while True:
        n = secrets.randbits(bits) | (3 << (bits - 2)) | 1      # top two bits: product has full length
        if n % E != 1 and _probable_prime(n):
            return n


def generate(bits=2048):
    while True:
        p, q = _prime(bits // 2), _prime(bits // 2)
        if abs(p - q) >> (bits // 2 - 100):
            break
    if p < q:
        p, q = q, p
    d = pow(E, -1, (p - 1) * (q - 1))
    return {"n": p * q, "e": E, "d": d, "p": p, "q": q}


# ------------------------------------------------------------------ DER
def _len(n):
    if n < 128:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _tlv(tag, body):
    return bytes([tag]) + _len(len(body)) + body


def _seq(*parts):
    return _tlv(0x30, b"".join(parts))


def _int(v):
    return _tlv(0x02, v.to_bytes(v.bit_length() // 8 + 1, "big"))


def _oid(dotted):
    a, b, *rest = [int(x) for x in dotted.split(".")]
    out = bytes([40 * a + b])
    for v in rest:
        chunk = [v & 0x7F]
        while v > 0x7F:
            v >>= 7
            chunk.append(0x80 | (v & 0x7F))
        out += bytes(reversed(chunk))
    return _tlv(0x06, out)


def _read(buf, i):
    """One TLV at buf[i] -> (tag, body, next index)."""
    tag, n = buf[i], buf[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7F
        n = int.from_bytes(buf[i:i + k], "big")
        i += k
    return tag, buf[i:i + n], i + n


# ------------------------------------------------------------------ PEM keys
def to_pem(k):
    der = _seq(_int(0), _int(k["n"]), _int(k["e"]), _int(k["d"]), _int(k["p"]), _int(k["q"]),
               _int(k["d"] % (k["p"] - 1)), _int(k["d"] % (k["q"] - 1)), _int(pow(k["q"], -1, k["p"])))
    b = base64.b64encode(der).decode()
    return "-----BEGIN RSA PRIVATE KEY-----\n%s\n-----END RSA PRIVATE KEY-----\n" % "\n".join(b[i:i + 64] for i in range(0, len(b), 64))


def from_pem(text):
    body = "".join(line for line in text.strip().splitlines() if not line.startswith("-----"))
    _, seq, _ = _read(base64.b64decode(body), 0)
    _, _, i = _read(seq, 0)                      # version
    tag, val, j = _read(seq, i)
    if tag == 0x30:                              # PKCS#8 (made by openssl genpkey): unwrap to PKCS#1
        _, inner, _ = _read(seq, j)
        _, seq, _ = _read(inner, 0)
        _, _, i = _read(seq, 0)
    nums = []
    for _ in range(5):
        _, val, i = _read(seq, i)
        nums.append(int.from_bytes(val, "big"))
    return dict(zip(("n", "e", "d", "p", "q"), nums))


# ------------------------------------------------------------------ signing and CSR
def _encoded(data, size):
    info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(data).digest()
    return b"\x00\x01" + b"\xff" * (size - len(info) - 3) + b"\x00" + info


def sign(k, data):
    size = (k["n"].bit_length() + 7) // 8
    return pow(int.from_bytes(_encoded(data, size), "big"), k["d"], k["n"]).to_bytes(size, "big")


def verify(n, e, data, sig):
    """True only for an RS256 signature of data made with the private key of (n, e)."""
    size = (n.bit_length() + 7) // 8
    s = int.from_bytes(sig, "big")
    if len(sig) != size or s >= n:
        return False
    # compare the whole encoded block: nothing in the signature is parsed
    return pow(s, e, n).to_bytes(size, "big") == _encoded(data, size)


def csr(k, host):
    """PKCS#10 request for one DNS name, DER."""
    rsa_alg = _seq(_oid("1.2.840.113549.1.1.1"), _tlv(0x05, b""))
    public = _seq(rsa_alg, _tlv(0x03, b"\x00" + _seq(_int(k["n"]), _int(k["e"]))))
    name = _seq(_tlv(0x31, _seq(_oid("2.5.4.3"), _tlv(0x0C, host.encode()))))
    san = _seq(_oid("2.5.29.17"), _tlv(0x04, _seq(_tlv(0x82, host.encode()))))
    attrs = _tlv(0xA0, _seq(_oid("1.2.840.113549.1.9.14"), _tlv(0x31, _seq(san))))
    info = _seq(_int(0), name, public, attrs)
    return _seq(info, _seq(_oid("1.2.840.113549.1.1.11"), _tlv(0x05, b"")), _tlv(0x03, b"\x00" + sign(k, info)))
