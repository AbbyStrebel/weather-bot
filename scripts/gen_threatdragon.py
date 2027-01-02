#!/usr/bin/env python3
"""Generate docs/threat-model/weather-bot.threatdragon.json in the Threat Dragon v2 format.

The structure mirrors what threatdragon.com itself saves (see td.vue/src/service/demo/
v2-threat-model.json upstream): X6 shapes, port groups, UUID ids, flow label markup.
IDs are derived with uuid5, so re-running produces identical output and clean git diffs.

Edit THREATS or the layout below, run this script, and keep THREAT_MODEL.md in step.
    python scripts/gen_threatdragon.py
"""

from __future__ import annotations

import json
import uuid
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs/threat-model/weather-bot.threatdragon.json"
NS = uuid.UUID("b1f5c7a0-0c1e-4a51-9a54-3f6a7e2d9c10")
VERSION = "2.5.0"


def uid(name: str) -> str:
    return str(uuid.uuid5(NS, name))


# key -> (title, STRIDE type, severity, status, description, mitigation)
THREATS = {
    "T1": (
        "Discord token leaked via repo, logs, image or CI",
        "Information disclosure",
        "High",
        "Mitigated",
        "The bot token gives full control of the bot account. It could leak through a commit, "
        "a log line, a container image layer or a CI log.",
        "Env var only. .env git-ignored and excluded from the image. gitleaks in CI. httpx and "
        "httpcore loggers set to WARNING. The token is never available to CI.",
    ),
    "T2": (
        "Malicious or vulnerable dependency or base image",
        "Tampering",
        "High",
        "Mitigated",
        "A compromised PyPI package or base image would run inside the bot process with access "
        "to the Discord token.",
        "Hash-locked requirements.txt installed with pip --require-hashes. Base image pinned by "
        "digest. pip-audit, Dependabot, CodeQL and Trivy in CI. Review Dependabot PRs.",
    ),
    "T3": (
        "Spoofed, tampered or oversized API response",
        "Spoofing",
        "Medium",
        "Mitigated",
        "A compromised or impersonated weather API could return malformed, huge or hostile data.",
        "HTTPS with certificate verification. 256 KiB streamed response cap. Pydantic validation "
        "into bounded models. Replies truncated to Discord's 2000 character limit.",
    ),
    "T4": (
        "Quota exhaustion or denial of service",
        "Denial of service",
        "Medium",
        "Mitigated",
        "Many users or accounts could flood the bot, exhaust the upstream free tier or tie up "
        "the event loop.",
        "Per-user cooldown on every command. Global cap of 5 concurrent upstream calls. 10 s "
        "timeout. 10-minute cache. Days and query length capped. Container memory and PID limits.",
    ),
    "T5": (
        "Crafted location string abuses the upstream request",
        "Tampering",
        "Medium",
        "Mitigated",
        "User input is forwarded to the geocoding API. A crafted string could try to inject "
        "parameters or path segments.",
        "Query sent as a URL-encoded httpx param, never string-built. Length cap of 100 "
        "characters and whitespace normalization, also enforced by Discord.",
    ),
    "T6": (
        "Mass-mention or Markdown/link injection in replies",
        "Tampering",
        "Low",
        "Accepted",
        "Text echoed into a public channel could ping people or render links under the bot's name.",
        "AllowedMentions.none(). Error messages are fixed strings. Only the API-provided place "
        "name (max 100 chars) is echoed and could contain Markdown in theory. Accepted.",
    ),
    "T7": (
        "Preferences DB disclosed or tampered with",
        "Information disclosure",
        "Low",
        "Mitigated",
        "The SQLite file holds Discord user IDs and a unit choice. Someone with the volume could "
        "read it, or recover rows deleted by /forgetme.",
        "Only user ID and unit stored. Parameterized SQL with a CHECK constraint. PRAGMA "
        "secure_delete=ON. /forgetme deletes the row. Backups and snapshots are out of scope.",
    ),
    "T8": (
        "Container breakout or excess privilege",
        "Elevation of privilege",
        "Medium",
        "Mitigated",
        "A bug in the bot or a dependency could be used to escape or abuse the container.",
        "Non-root user, read-only root filesystem, cap_drop ALL, no-new-privileges, memory and "
        "PID limits, no published ports, init: true.",
    ),
    "T9": (
        "Compromised CI workflow or action",
        "Elevation of privilege",
        "High",
        "Mitigated",
        "A malicious action or workflow change could tamper with builds or merge unreviewed code.",
        "Actions pinned by SHA. contents: read by default. persist-credentials false. No Discord "
        "token in CI. CI green bound to the GitHub Actions app and fails on skipped jobs. Branch "
        "protection on main.",
    ),
    "T10": (
        "No per-user audit trail",
        "Repudiation",
        "Low",
        "Accepted",
        "The bot cannot prove who ran which command.",
        "Logs command name and error class only, never user content. No per-user audit trail. "
        "Accepted for v1. Revisit if moderation features are added.",
    ),
}

PORT_ATTRS = {
    "circle": {
        "r": 4,
        "magnet": True,
        "stroke": "#5F95FF",
        "strokeWidth": 1,
        "fill": "#fff",
        "style": {"visibility": "hidden"},
    }
}
PORTS_TEMPLATE = {
    "groups": {g: {"position": g, "attrs": PORT_ATTRS} for g in ("top", "right", "bottom", "left")},
}

_counter = {"n": 0}


def threats_for(keys: list[str], owner: str) -> list[dict]:
    out = []
    for key in keys:
        title, stride, severity, status, desc, mitigation = THREATS[key]
        _counter["n"] += 1
        out.append(
            {
                "id": uid(f"threat-{key}-{owner}"),
                "title": title,
                "status": status,
                "severity": severity,
                "type": stride,
                "description": desc,
                "mitigation": mitigation,
                "modelType": "STRIDE",
                "number": _counter["n"],
                "score": "",
            }
        )
    return out


def has_open(threats: list[dict]) -> bool:
    return any(t["status"] == "Open" for t in threats)


def ports(name: str) -> dict:
    return {
        **PORTS_TEMPLATE,
        "items": [
            {"group": g, "id": uid(f"port-{name}-{g}")} for g in ("top", "right", "bottom", "left")
        ],
    }


def node(
    name: str,
    shape: str,
    label: str,
    x: int,
    y: int,
    w: int,
    h: int,
    ttype: str,
    keys: list[str],
    extra: dict | None = None,
) -> dict:
    threats = threats_for(keys, name)
    line = {
        "stroke": "red" if has_open(threats) else "#333333",
        "strokeWidth": 1,
        "strokeDasharray": None,
    }
    if shape == "store":
        attrs = {"text": {"text": label}, "topLine": line, "bottomLine": line}
    else:
        attrs = {"text": {"text": label}, "body": line}
    data = {
        "type": ttype,
        "name": label,
        "description": "",
        "outOfScope": False,
        "reasonOutOfScope": "",
        "hasOpenThreats": has_open(threats),
        "isTrustBoundary": False,
        "threats": threats,
    }
    data.update(extra or {})
    return {
        "shape": shape,
        "id": uid(f"cell-{name}"),
        "position": {"x": x, "y": y},
        "size": {"width": w, "height": h},
        "attrs": attrs,
        "visible": True,
        "zIndex": 1,
        "ports": ports(name),
        "data": data,
    }


def flow(
    name: str,
    label: str,
    src: str,
    dst: str,
    keys: list[str],
    *,
    encrypted: bool = True,
    public: bool = True,
    protocol: str = "HTTPS",
    dashed: bool = False,
) -> dict:
    threats = threats_for(keys, name)
    return {
        "shape": "flow",
        "id": uid(f"cell-{name}"),
        "zIndex": 10,
        "width": 200,
        "height": 100,
        "source": {"cell": uid(f"cell-{src}")},
        "target": {"cell": uid(f"cell-{dst}")},
        "vertices": [],
        "connector": "smooth",
        "attrs": {
            "line": {
                "stroke": "red" if has_open(threats) else "#333333",
                "strokeWidth": 1,
                "targetMarker": {"name": "block"},
                "strokeDasharray": "2 2" if dashed else None,
            }
        },
        "labels": [
            {
                "markup": [
                    {"tagName": "ellipse", "selector": "labelBody"},
                    {"tagName": "text", "selector": "labelText"},
                ],
                "attrs": {
                    "labelText": {
                        "text": label,
                        "textAnchor": "middle",
                        "textVerticalAnchor": "middle",
                    },
                    "labelBody": {
                        "ref": "labelText",
                        "refRx": "50%",
                        "refRy": "60%",
                        "fill": "#fff",
                        "strokeWidth": 0,
                    },
                },
                "position": 0.5,
            }
        ],
        "data": {
            "type": "tm.Flow",
            "name": label,
            "description": "",
            "outOfScope": False,
            "reasonOutOfScope": "",
            "hasOpenThreats": has_open(threats),
            "isBidirectional": False,
            "isEncrypted": encrypted,
            "isPublicNetwork": public,
            "protocol": protocol,
            "isTrustBoundary": False,
            "threats": threats,
        },
    }


def boundary(name: str, label: str, x: int, y: int, w: int, h: int) -> dict:
    return {
        "shape": "trust-boundary-box",
        "id": uid(f"cell-{name}"),
        "zIndex": -50,
        "position": {"x": x, "y": y},
        "size": {"width": w, "height": h},
        "attrs": {"label": {"text": label}},
        "visible": True,
        "data": {
            "type": "tm.BoundaryBox",
            "name": label,
            "description": "",
            "isTrustBoundary": True,
            "hasOpenThreats": False,
        },
    }


def build() -> dict:
    cells = [
        boundary("host", "Home server", 470, 20, 400, 330),
        node(
            "user",
            "actor",
            "Discord user",
            30,
            120,
            140,
            70,
            "tm.Actor",
            [],
            {"providesAuthentication": False},
        ),
        node(
            "discord",
            "actor",
            "Discord platform",
            250,
            120,
            150,
            70,
            "tm.Actor",
            [],
            {"providesAuthentication": True},
        ),
        node(
            "bot",
            "process",
            "weather-bot container",
            560,
            100,
            140,
            110,
            "tm.Process",
            ["T1", "T8", "T10"],
            {"privilegeLevel": "non-root", "handlesCardPayment": False},
        ),
        node(
            "db",
            "store",
            "Prefs SQLite",
            560,
            260,
            150,
            70,
            "tm.Store",
            ["T7"],
            {"isALog": False, "isEncrypted": False, "isSigned": False, "storesCredentials": False},
        ),
        node(
            "meteo",
            "actor",
            "Open-Meteo API",
            980,
            120,
            150,
            70,
            "tm.Actor",
            [],
            {"providesAuthentication": False},
        ),
        node(
            "gh",
            "actor",
            "GitHub (repo, Actions, GHCR)",
            470,
            420,
            200,
            70,
            "tm.Actor",
            ["T2", "T9"],
            {"providesAuthentication": True},
        ),
        flow("f1", "Slash command", "user", "discord", []),
        flow("f2", "Interaction (gateway)", "discord", "bot", ["T4"]),
        flow("f3", "Geocode + forecast request", "bot", "meteo", ["T5"]),
        flow("f3r", "Weather JSON response", "meteo", "bot", ["T3"]),
        flow(
            "f4",
            "Read/write unit pref",
            "bot",
            "db",
            [],
            encrypted=False,
            public=False,
            protocol="SQLite (local file)",
        ),
        flow("f6", "Reply message", "bot", "discord", ["T6"]),
        flow("f5", "Image pull / deploy", "gh", "bot", [], dashed=True),
    ]
    # T1..T10 must each appear exactly once.
    # (T3 lives on the response flow, T5 on the request flow, T6 on the reply flow.)
    return {
        "version": VERSION,
        "summary": {
            "title": "weather-bot",
            "owner": "AbbyStrebel",
            "description": "Discord weather bot (Python). STRIDE threat model, v1.",
            "id": 0,
        },
        "detail": {
            "configuration": {"renderMarkdown": True},
            "contributors": [{"name": "Abby Strebel"}],
            "diagrams": [
                {
                    "id": 0,
                    "title": "Runtime and delivery data flow",
                    "diagramType": "STRIDE",
                    "description": "",
                    "placeholder": "Runtime and delivery data flow",
                    "thumbnail": "./public/content/images/thumbnail.stride.jpg",
                    "version": VERSION,
                    "cells": cells,
                }
            ],
            "diagramTop": 1,
            "reviewer": "",
            "threatTop": _counter["n"],
        },
    }


def main() -> None:
    model = build()
    OUT.write_text(json.dumps(model, indent=2) + "\n")
    print(f"wrote {OUT.relative_to(Path.cwd()) if OUT.is_relative_to(Path.cwd()) else OUT}")


if __name__ == "__main__":
    main()
