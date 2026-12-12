"""The browser (web/calculator.js) and server (navigator/calculator.py) must agree."""

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from navigator import ValidationError, calculate

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js not installed")

SCRIPT = """
const C = require(process.argv[1]);
const data = require(process.argv[2]);
const cases = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = cases.map((c) => { try { return C.calculate(c, data); } catch (e) { return { errors: e.errors }; } });
process.stdout.write(JSON.stringify(out));
"""


def random_case(rng, data):
    case = {}
    for key, spec in data["inputs"].items():
        if rng.random() < 0.15:
            continue  # leave to default
        if spec["type"] == "enum":
            case[key] = rng.choice(spec["options"])
        elif spec["type"] == "int":
            case[key] = rng.randint(spec["min"], spec["max"])
        else:
            case[key] = round(rng.uniform(spec["min"], spec["max"]), 2)
    return case


def run_js(cases):
    proc = subprocess.run(
        [NODE, "-e", SCRIPT, str(ROOT / "web" / "calculator.js"), str(ROOT / "data" / "emission_factors.json")],
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def test_python_and_js_agree(data):
    rng = random.Random(42)
    cases = [{}] + [random_case(rng, data) for _ in range(200)]
    cases += [{"commute_km": ""}, {"commute_mode": "rocket"}, {"household_size": 1.5}, {"ac_hours": 99}]
    js = run_js(cases)
    for case, j in zip(cases, js, strict=True):
        try:
            py = calculate(case, data)
        except ValidationError as exc:
            assert set(j["errors"]) == set(exc.errors), case
            continue
        assert j["total_kg_day"] == pytest.approx(py["total_kg_day"], rel=1e-12, abs=1e-12), case
        assert j["plan"]["kg_day"] == pytest.approx(py["plan"]["kg_day"], rel=1e-12, abs=1e-12), case
        for a, b in zip(j["activities"], py["activities"], strict=True):
            assert a["id"] == b["id"]
            assert a["kg_day"] == pytest.approx(b["kg_day"], rel=1e-12, abs=1e-12)
        assert [r["id"] for r in j["recommendations"]] == [r["id"] for r in py["recommendations"]], case
        assert [r["in_plan"] for r in j["recommendations"]] == [r["in_plan"] for r in py["recommendations"]]
        for a, b in zip(j["recommendations"], py["recommendations"], strict=True):
            assert a["saving_kg_day"] == pytest.approx(b["saving_kg_day"], rel=1e-9, abs=1e-12)
            assert a["title"] == b["title"]
            assert a["detail"] == b["detail"]
