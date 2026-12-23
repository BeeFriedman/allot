"""Prove that environment variables cannot make Allot send telemetry.

Each case runs in a fresh process because OpenTelemetry keeps global state. An audit
hook blocks and records every DNS lookup and outgoing connection.
"""

import json
import os
import subprocess
import sys

PROBE = """
import json, sys

attempts = []

def block_network(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        attempts.append(event)
        raise ConnectionRefusedError("network is blocked in this test")

sys.addaudithook(block_network)

from fastapi import FastAPI
from fastapi.testclient import TestClient
from allot.main import create_app

app = create_app() if sys.argv[1] == "allot" else FastAPI()

@app.get("/probe")
def probe():
    return {}

# Leaving the block shuts the app down, which flushes any pending telemetry.
with TestClient(app, base_url="http://127.0.0.1") as client:
    assert client.get("/probe").status_code == 200

print(json.dumps(attempts))
"""


def network_attempts(app: str) -> list[str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OTEL_", "FASTAPI_OTEL_"))}
    env |= {
        "FASTAPI_OTEL_AUTO_CONFIGURE": "true",
        "OTEL_EXPORTER_OTLP_ENDPOINT": "http://127.0.0.1:9",
        "OTEL_EXPORTER_OTLP_TIMEOUT": "1",
    }
    result = subprocess.run(
        [sys.executable, "-c", PROBE, app], env=env, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_probe_detects_telemetry_when_it_is_enabled() -> None:
    # Control: a plain FastAPI app does try to connect. Without this, the test below
    # could pass just because nothing was able to export.
    assert network_attempts("plain fastapi") != []


def test_allot_never_connects_even_when_environment_enables_telemetry() -> None:
    assert network_attempts("allot") == []
