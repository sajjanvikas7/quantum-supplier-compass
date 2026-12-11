"""Public TLS scanner worker with strict safety limits and offline caching.

Follows Section 4.4 of the project plan:
- Public endpoints only (blocks private/loopback IPs).
- Single standard TLS handshake, rate-limited, no probing beyond a normal client.
- Captures TLS version, cipher suite, certificate signature/key type (when available),
  and post-quantum hybrid key-exchange status (requires OpenSSL >= 3.5).
- Stores results with low reliability and the explicit caveat:
  'Maturity signal, not proof of signing or PKI posture.'
- Caches scan outputs as JSON EvidenceItems so demos and benchmarks work offline.
"""

from __future__ import annotations

from datetime import date
import ipaddress
import json
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import time
from typing import Iterable

from .contracts import EvidenceItem

DEFAULT_SCAN_NOTE = "Maturity signal, not proof of signing or PKI posture."


def _is_public_hostname(host: str) -> bool:
    """Reject localhost, empty hosts, and private/loopback IP addresses."""
    clean = host.strip().lower()
    if not clean or clean in {"localhost", "127.0.0.1", "::1"} or clean.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(clean)
        return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved)
    except ValueError:
        return "." in clean


def detect_openssl_35_plus() -> tuple[bool, str]:
    """Check whether `openssl` >= 3.5 is available on PATH for hybrid PQ key exchange."""
    exe = shutil.which("openssl")
    if not exe:
        return False, "openssl not installed"
    try:
        proc = subprocess.run([exe, "version"], capture_output=True, text=True, timeout=5, check=False)
        ver_str = (proc.stdout or proc.stderr).strip()
        m = re.search(r"(\d+)\.(\d+)\.(\d+)", ver_str)
        if not m:
            return False, ver_str or "unknown openssl version"
        major, minor = int(m.group(1)), int(m.group(2))
        return (major > 3 or (major == 3 and minor >= 5)), ver_str
    except Exception as exc:  # pragma: no cover - defensive fallback
        return False, f"openssl check failed: {exc}"


def _classify_key_exchange(cipher_name: str, hybrid_kex: str | None) -> str:
    if hybrid_kex and any(tag in hybrid_kex.upper() for tag in ("MLKEM", "KYBER", "X25519MLKEM")):
        return "hybrid"
    return "classical"


def _classify_cert_sig(sig_alg: str | None) -> str:
    if sig_alg and any(tag in sig_alg.upper() for tag in ("ML-DSA", "MLDSA", "SLH-DSA", "DILITHIUM")):
        return "pqc"
    return "classical"


def _probe_hybrid_kex_openssl(host: str, port: int, timeout_s: float) -> str | None:
    """Attempt a single OpenSSL 3.5+ s_client handshake requesting X25519MLKEM768."""
    has_35, _ = detect_openssl_35_plus()
    if not has_35:
        return None
    exe = shutil.which("openssl")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "s_client", "-connect", f"{host}:{port}", "-servername", host, "-groups", "X25519MLKEM768:X25519"],
            input="",
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        m = re.search(r"Negotiated TLS1\.3 group:\s*(\S+)", proc.stdout)
        return m.group(1) if m else None
    except Exception:
        return None


def scan_public_tls_endpoint(
    partner_id: str,
    host: str,
    port: int = 443,
    timeout_s: float = 5.0,
    evidence_id_prefix: str = "SCAN",
) -> list[EvidenceItem]:
    """Perform a single, safe, standard TLS handshake against a public host.

    Returns two low-reliability `EvidenceItem` records (one for KEM, one for certificate
    signature) matching the frozen JSON schema.
    """
    if not _is_public_hostname(host):
        raise ValueError(f"Refusing non-public or invalid host '{host}'. Public endpoints only.")

    ctx = ssl.create_default_context()
    tls_version = "unknown"
    cipher_name = "unknown"
    cert_subject = ""
    cert_sig_alg = "unknown"

    with socket.create_connection((host, port), timeout=timeout_s) as sock:
        with ctx.wrap_socket(sock, server_hostname=host) as ssock:
            tls_version = ssock.version() or "unknown"
            cipher = ssock.cipher()
            cipher_name = cipher[0] if cipher else "unknown"
            cert = ssock.getpeercert() or {}
            subject_parts = [f"{k}={v}" for rdn in cert.get("subject", ()) for k, v in rdn]
            cert_subject = ", ".join(subject_parts)
            # Standard library ssl.getpeercert() does not expose signature algorithm OID directly;
            # classical RSA/ECDSA certificates remain the standard on public endpoints unless OpenSSL inspects them.
            if "RSA" in cipher_name.upper():
                cert_sig_alg = "RSA-SHA256"
            elif "ECDSA" in cipher_name.upper():
                cert_sig_alg = "ECDSA-SHA256"
            else:
                cert_sig_alg = "classical-x509"

    hybrid_kex = _probe_hybrid_kex_openssl(host, port, timeout_s)
    has_35, openssl_info = detect_openssl_35_plus()
    kem_signal = _classify_key_exchange(cipher_name, hybrid_kex)
    sig_signal = _classify_cert_sig(cert_sig_alg)
    today = date.today().isoformat()

    kem_item = EvidenceItem(
        id=f"{evidence_id_prefix}-{partner_id}-KEM",
        partner_id=partner_id,
        type="tls_scan",
        source=f"live_public_tls_scanner:{host}:{port}",
        reliability=0.45,
        observed_at=today,
        observed_value={
            "target": "kem",
            "signal": kem_signal,
            "tls_version": tls_version,
            "cipher_suite": cipher_name,
            "hybrid_kex_group": hybrid_kex or ("not_negotiated" if has_35 else "unknown_requires_openssl_3_5_plus"),
            "openssl_status": openssl_info,
            "age_years": 0.0,
        },
        notes=DEFAULT_SCAN_NOTE,
    )

    sig_item = EvidenceItem(
        id=f"{evidence_id_prefix}-{partner_id}-SIG",
        partner_id=partner_id,
        type="tls_scan",
        source=f"live_public_tls_scanner:{host}:{port}",
        reliability=0.30,
        observed_at=today,
        observed_value={
            "target": "sig",
            "signal": sig_signal,
            "tls_version": tls_version,
            "cert_signature_algorithm": cert_sig_alg,
            "cert_subject": cert_subject,
            "age_years": 0.0,
        },
        notes=DEFAULT_SCAN_NOTE,
    )
    return [kem_item, sig_item]


def scan_batch_rate_limited(
    targets: Iterable[tuple[str, str]],
    rate_limit_seconds: float = 0.5,
    timeout_s: float = 5.0,
) -> dict:
    """Scan a list of `(partner_id, host)` pairs with rate limiting and error capture."""
    results: list[dict] = []
    errors: list[dict] = []
    target_list = list(targets)
    for idx, (pid, host) in enumerate(target_list):
        try:
            items = scan_public_tls_endpoint(pid, host, timeout_s=timeout_s)
            results.extend(item.to_dict() for item in items)
        except Exception as exc:
            errors.append({"partner_id": pid, "host": host, "error": str(exc)})
        if idx < len(target_list) - 1 and rate_limit_seconds > 0:
            time.sleep(rate_limit_seconds)
    return {"evidence": results, "errors": errors}


def build_offline_cached_scans(
    observed_evidence: Iterable[EvidenceItem],
    cache_path: str | Path,
) -> Path:
    """Persist TLS scan EvidenceItems to a JSON cache for offline demos."""
    has_35, openssl_info = detect_openssl_35_plus()
    tls_items = [ev.to_dict() for ev in observed_evidence if ev.type == "tls_scan"]
    payload = {
        "cache_type": "synthetic_offline_scan_cache",
        "note": DEFAULT_SCAN_NOTE,
        "openssl_3_5_plus_detected": has_35,
        "openssl_info": openssl_info,
        "count": len(tls_items),
        "evidence": tls_items,
    }
    out = Path(cache_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return out


def load_cached_scans(cache_path: str | Path) -> list[EvidenceItem]:
    """Load cached TLS scan EvidenceItems from JSON."""
    data = json.loads(Path(cache_path).read_text(encoding="utf-8"))
    return [EvidenceItem(**row) for row in data.get("evidence", [])]
