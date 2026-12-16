"""Probe an existing loopback-only installation without credentials or fixture mutations."""

import argparse
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def loopback_origin(value):
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Probe is restricted to credential-free loopback HTTP URLs")
    return parsed


def fetch(url):
    loopback_origin(url)
    try:
        response = build_opener(NoRedirect()).open(url, timeout=15)
    except HTTPError as error:
        response = error
    with response:
        body = response.read(2 * 1024 * 1024 + 1)
        if len(body) > 2 * 1024 * 1024:
            raise ValueError("Unexpected oversized local response")
        return response.status, response.headers.get_content_type(), body


def json_response(result):
    status, content_type, body = result
    if status != 200 or content_type != "application/json":
        raise ValueError("Expected a successful JSON API, not HTML or an unrelated local service")
    return json.loads(body)


def service_state(row):
    return {
        "name": row["Name"],
        "state": row["State"],
        "image_reference": row["Image"],
        "exit_code": row["ExitCode"],
        "health": row.get("Health"),
        "service": row["Service"],
        "publishers": row.get("Publishers") or [],
    }


def run(base_url, wsl):
    source = Path(__file__).read_bytes()
    parsed = loopback_origin(base_url)
    if parsed.path not in {"", "/"}:
        raise ValueError("Base URL must be an origin, not a path")
    base_url = base_url.rstrip("/")
    compose = ["docker", "compose", "-p", "mulenet", "ps", "--all", "--format", "json"]
    command = ["wsl", "--user", "root", "--exec", *compose] if wsl else compose
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True, timeout=30)
    # Compose emits one JSON object per container, not a single JSON array.
    services = [service_state(json.loads(line)) for line in result.stdout.splitlines() if line.strip()]
    required = {"frontend", "backend", "ml_service", "postgres", "redis", "kafka", "keycloak"}
    running = {row["service"] for row in services if row["state"] == "running"}
    if not required <= running or any(row["health"] not in {None, "", "healthy"} for row in services):
        raise ValueError("Expected every declared service running with no pending/unhealthy container")
    if any(row["service"] == "migrate" and row["exit_code"] != 0 for row in services):
        raise ValueError("The existing schema migration failed")
    for row in services:
        for published in row["publishers"]:
            if published.get("PublishedPort", 0) and published.get("URL") not in {"127.0.0.1", "::1"}:
                raise ValueError("A service is published beyond loopback")
    status, content_type, html = fetch(base_url + "/")
    if status != 200 or content_type != "text/html" or b"MuleNet | Investigator Console" not in html:
        raise ValueError("Expected the actual investigator console")
    health = json_response(fetch(base_url + "/api/health"))
    if health.get("status") != "alive":
        raise ValueError("Backend health contract mismatch")
    auth = json_response(fetch(base_url + "/api/v1/auth/config"))
    if auth.get("mode") != "oidc" or auth.get("client_id") != "mulenet-ui":
        raise ValueError("Expected the existing OIDC installation; no demo/auth fallback")
    issuer = auth.get("issuer", "")
    loopback_origin(issuer)
    discovery = json_response(fetch(issuer.rstrip("/") + "/.well-known/openid-configuration"))
    if discovery.get("issuer") != issuer:
        raise ValueError("OIDC issuer mismatch")
    rejected_status, _, _ = fetch(base_url + "/api/v1/alerts")
    if rejected_status not in {401, 403}:
        raise ValueError("Unauthenticated alert read was not rejected")
    if Path(__file__).read_bytes() != source:
        raise ValueError("Probe source changed during execution")
    return {
        "scope": "Existing local installation availability and unauthenticated alert boundary; not login, model freshness, benchmark or production acceptance",
        "recorded_at": datetime.now(UTC).isoformat(),
        "website": base_url,
        "services": services,
        "oidc_issuer": issuer,
        "auth_mode": auth["mode"],
        "health": health,
        "unauthenticated_alert_status": rejected_status,
        "public_internet_deployment": False,
        "credentials_read_or_changed": False,
        "source_sha256": {"scripts/record_live_services.py": hashlib.sha256(source).hexdigest()},
        "source_unchanged_during_run": True,
        "passed": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:3000")
    parser.add_argument("--wsl", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "reports/runs/phase6-hosted/live-local-services.json")
    args = parser.parse_args()
    try:
        report = run(args.base_url, args.wsl)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        report = {
            "passed": False,
            "scope": "Local availability probe failed; prior receipts are not reused",
            "reason": str(error),
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    raise SystemExit(0 if report["passed"] else 1)


if __name__ == "__main__":
    main()
