"""Certificate from Let's Encrypt for a name that points at 127.0.0.1, proven through DNS (DNS-01).

The usual web check can't reach 127.0.0.1, so a TXT record is put on _acme-challenge.<host>:
with your own Cloudflare token (own domain), or by asking the Whip site (approved accounts).
Keys are made in Python on this PC and never leave it.
"""

import base64
import hashlib
import json
import os
import ssl
import time
import urllib.error
import urllib.request

import pyrsa
from common import DATA_DIR, log

LE_PROD = "https://acme-v02.api.letsencrypt.org/directory"
LE_STAGING = "https://acme-staging-v02.api.letsencrypt.org/directory"
CF_API = "https://api.cloudflare.com/client/v4"
ACCOUNT_KEY = os.path.join(DATA_DIR, "acme-account.pem")
CERT_KEY = os.path.join(DATA_DIR, "relay-key.pem")
CERT_PEM = os.path.join(DATA_DIR, "relay-cert.pem")       # leaf + chain
CERT_INFO = os.path.join(DATA_DIR, "relay-cert.json")


def b64u(b):
    if isinstance(b, str):
        b = b.encode()
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def ensure_key(path):
    if not os.path.isfile(path):
        with open(path, "w", encoding="ascii") as f:
            f.write(pyrsa.to_pem(pyrsa.generate(2048)))
    return path


def load_key(path):
    with open(path, encoding="ascii") as f:
        return pyrsa.from_pem(f.read())


def jwk(key):
    n = key["n"].to_bytes((key["n"].bit_length() + 7) // 8, "big")
    return {"e": b64u((65537).to_bytes(3, "big")), "kty": "RSA", "n": b64u(n)}


def thumbprint(j):
    return b64u(hashlib.sha256(json.dumps(j, sort_keys=True, separators=(",", ":")).encode()).digest())


# ------------------------------------------------------------------ Cloudflare DNS
def cf(token, method, path, body=None):
    req = urllib.request.Request(CF_API + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        d = json.loads(r.read())
    if not d.get("success"):
        raise RuntimeError("Cloudflare: %s" % d.get("errors"))
    return d.get("result")


def cf_zone(token, domain):
    z = cf(token, "GET", "/zones?name=" + domain)
    if not z:
        raise RuntimeError("Cloudflare 토큰으로 %s 영역을 볼 수 없어요" % domain)
    return z[0]["id"]


class CloudflareDNS:
    """Own domain: write the TXT record with your own API token."""

    def __init__(self, domain, token):
        self.domain, self.token, self.records = domain, token, []

    def add_txt(self, name, value):
        if not self.records:
            self.zone = cf_zone(self.token, self.domain)
        rec = cf(self.token, "POST", "/zones/%s/dns_records" % self.zone, {"type": "TXT", "name": name, "content": value, "ttl": 60})
        self.records.append(rec["id"])

    def cleanup(self):
        for rid in self.records:
            try:
                cf(self.token, "DELETE", "/zones/%s/dns_records/%s" % (self.zone, rid))
            except Exception as e:
                log("acme: TXT cleanup failed", repr(e))
        self.records = []


class SiteDNS:
    """Approved account: the Whip site writes the TXT record for this PC's own name only."""

    def __init__(self, site, key):
        self.site, self.key = site, key

    def call(self, path, body):
        req = urllib.request.Request(self.site + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": "Bearer " + self.key, "Content-Type": "application/json",
                                              "User-Agent": "Whip"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error")
            except Exception:
                msg = None
            raise RuntimeError(msg or "Whip 서버 오류 %d" % e.code)

    def add_txt(self, name, value):
        self.call("/api/app/dns", {"value": value})       # the server decides the record name from the key

    def cleanup(self):
        try:
            self.call("/api/app/dns/clear", {})
        except Exception as e:
            log("acme: TXT cleanup failed", repr(e)[:120])


def txt_visible(name, value):
    """True once a public resolver (Cloudflare DoH) returns the TXT value."""
    try:
        req = urllib.request.Request("https://cloudflare-dns.com/dns-query?name=%s&type=TXT" % name,
                                     headers={"Accept": "application/dns-json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            ans = json.loads(r.read()).get("Answer") or []
        return any(value in a.get("data", "") for a in ans)
    except Exception:
        return False


# ------------------------------------------------------------------ ACME
class Acme:
    def __init__(self, directory):
        with urllib.request.urlopen(directory, timeout=20) as r:
            self.dir = json.loads(r.read())
        self.key = ensure_key(ACCOUNT_KEY)
        self.rsa = load_key(self.key)
        self.jwk = jwk(self.rsa)
        self.kid = None
        self.nonce = None

    def _nonce(self):
        if self.nonce:
            n, self.nonce = self.nonce, None
            return n
        req = urllib.request.Request(self.dir["newNonce"], method="HEAD")
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.headers["Replay-Nonce"]

    def post(self, url, payload, raw=False):
        for attempt in range(3):
            prot = {"alg": "RS256", "nonce": self._nonce(), "url": url}
            if self.kid:
                prot["kid"] = self.kid
            else:
                prot["jwk"] = self.jwk
            p64 = b64u(json.dumps(prot))
            b64 = "" if payload is None else b64u(json.dumps(payload))
            sig = pyrsa.sign(self.rsa, ("%s.%s" % (p64, b64)).encode())
            body = json.dumps({"protected": p64, "payload": b64, "signature": b64u(sig)}).encode()
            req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/jose+json"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    self.nonce = r.headers.get("Replay-Nonce")
                    data = r.read()
                    return (data if raw else (json.loads(data) if data else {})), r.headers
            except urllib.error.HTTPError as e:
                self.nonce = e.headers.get("Replay-Nonce")
                err = e.read()
                if b"badNonce" in err and attempt < 2:
                    continue
                raise RuntimeError("Let's Encrypt %d: %s" % (e.code, err[:300].decode(errors="ignore")))

    def account(self):
        _, h = self.post(self.dir["newAccount"], {"termsOfServiceAgreed": True})
        self.kid = h["Location"]

    def wait(self, url, done=("valid",), bad=("invalid",), timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            d, _ = self.post(url, None)
            if d.get("status") in done:
                return d
            if d.get("status") in bad:
                raise RuntimeError("인증 실패: %s" % json.dumps(d)[:300])
            time.sleep(3)
        raise RuntimeError("Let's Encrypt 응답 시간 초과")


def issue(host, dns, staging=False, progress=lambda m: None):
    """Get a certificate for host, using dns (CloudflareDNS or SiteDNS) for the check. Returns info dict."""
    acme = Acme(LE_STAGING if staging else LE_PROD)
    progress("계정 준비")
    acme.account()
    order, h = acme.post(acme.dir["newOrder"], {"identifiers": [{"type": "dns", "value": host}]})
    order_url = h["Location"]
    try:
        for az_url in order["authorizations"]:
            az, _ = acme.post(az_url, None)
            if az.get("status") == "valid":
                continue
            ch = next(c for c in az["challenges"] if c["type"] == "dns-01")
            value = b64u(hashlib.sha256(("%s.%s" % (ch["token"], thumbprint(acme.jwk))).encode()).digest())
            name = "_acme-challenge." + host
            progress("DNS 확인 레코드 추가")
            dns.add_txt(name, value)
            end = time.time() + 120
            while not txt_visible(name, value) and time.time() < end:
                time.sleep(4)
            time.sleep(5)
            progress("Let's Encrypt 확인 중")
            acme.post(ch["url"], {})
            acme.wait(az_url)
        csr = pyrsa.csr(load_key(ensure_key(CERT_KEY)), host)
        progress("인증서 발급")
        acme.post(order["finalize"], {"csr": b64u(csr)})
        order = acme.wait(order_url, bad=("invalid",))
        chain, _ = acme.post(order["certificate"], None, raw=True)
    finally:
        dns.cleanup()
    with open(CERT_PEM, "wb") as f:
        f.write(chain)
    not_after = ssl.cert_time_to_seconds(ssl._ssl._test_decode_cert(CERT_PEM)["notAfter"])   # first cert = ours
    info = {"host": host, "notAfter": not_after, "issued": time.time(), "staging": staging}
    with open(CERT_INFO, "w", encoding="utf-8") as f:
        json.dump(info, f)
    progress("완료")
    return info


def cert_info():
    try:
        with open(CERT_INFO, encoding="utf-8") as f:
            d = json.load(f)
        if os.path.isfile(CERT_PEM) and os.path.isfile(CERT_KEY):
            return d
    except (OSError, ValueError):
        pass
    return None


def needs_renewal(host):
    d = cert_info()
    return not d or d.get("staging") or d.get("host") != host or d["notAfter"] - time.time() < 25 * 86400
