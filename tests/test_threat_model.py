"""Keeps the Threat Dragon file, its generator and THREAT_MODEL.md from drifting apart."""

import importlib.util
import json
import re
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = ROOT / "docs/threat-model/weather-bot.threatdragon.json"
MD_PATH = ROOT / "docs/threat-model/THREAT_MODEL.md"


def load_generator():
    spec = importlib.util.spec_from_file_location("gen_td", ROOT / "scripts/gen_threatdragon.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cells():
    return json.loads(JSON_PATH.read_text())["detail"]["diagrams"][0]["cells"]


def test_committed_json_matches_generator():
    gen = load_generator()
    expected = json.dumps(gen.build(), indent=2) + "\n"
    assert JSON_PATH.read_text() == expected, "run: python scripts/gen_threatdragon.py"


def test_required_threat_dragon_fields():
    model = json.loads(JSON_PATH.read_text())
    assert model["summary"]["title"]
    diagram = model["detail"]["diagrams"][0]
    for key in ("diagramType", "id", "thumbnail", "title", "version"):
        assert key in diagram
    for cell in diagram["cells"]:
        assert cell["data"]["type"].startswith("tm.")
        for threat in cell["data"].get("threats", []):
            for key in ("description", "mitigation", "severity", "status", "title", "type"):
                assert threat[key] != "" or key == "score"


def test_ids_are_unique_uuids_and_flows_connect_known_cells():
    all_cells = cells()
    ids = [c["id"] for c in all_cells]
    assert len(ids) == len(set(ids))
    for i in ids:
        uuid.UUID(i)
    known = set(ids)
    for c in all_cells:
        if c["shape"] == "flow":
            assert c["source"]["cell"] in known
            assert c["target"]["cell"] in known


def test_every_documented_threat_is_in_the_diagram_exactly_once():
    documented = set(re.findall(r"^\| (T\d+) \|", MD_PATH.read_text(), flags=re.M))
    gen = load_generator()
    assert documented == set(gen.THREATS)
    titles = [t["title"] for c in cells() for t in c["data"].get("threats", [])]
    assert sorted(titles) == sorted(v[0] for v in gen.THREATS.values())


def test_open_threats_flag_matches_threat_status():
    for c in cells():
        threats = c["data"].get("threats", [])
        assert c["data"]["hasOpenThreats"] == any(t["status"] == "Open" for t in threats)
