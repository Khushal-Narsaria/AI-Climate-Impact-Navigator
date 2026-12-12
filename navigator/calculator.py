"""Carbon footprint calculator.

Every number comes from ``data/emission_factors.json``. The browser version in
``web/calculator.js`` implements the same rules, and ``tests/test_parity.py``
checks that both give identical results.

Results are kg CO2 per person per day. Household-level items (electricity,
cooking, waste) are divided by the household size; the commute is personal.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "emission_factors.json"

ACTIVITIES = [
    ("transport", "Commute", "travel"),
    ("cooling", "Air conditioning", "electricity"),
    ("lighting", "Lighting", "electricity"),
    ("fridge", "Refrigerator", "electricity"),
    ("laundry", "Washing machine", "electricity"),
    ("cooking", "Cooking gas (LPG)", "cooking"),
    ("organic", "Organic waste", "waste"),
    ("plastic", "Plastic waste", "waste"),
]

PRIVATE_CARS = ("car_petrol", "car_diesel")


def load_data(path: Path | str = DATA_PATH) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class ValidationError(ValueError):
    def __init__(self, errors: dict[str, str]):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def defaults(data: dict[str, Any]) -> dict[str, Any]:
    return {key: spec["default"] for key, spec in data["inputs"].items()}


def validate(raw: dict[str, Any] | None, data: dict[str, Any]) -> dict[str, Any]:
    """Return clean, typed inputs or raise ValidationError.

    Missing keys fall back to their defaults. A key that is present but blank,
    non-numeric, out of range or not an allowed option is an error.
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValidationError({"_": "Expected a JSON object of inputs."})
    clean: dict[str, Any] = {}
    errors: dict[str, str] = {}
    for key, spec in data["inputs"].items():
        if key not in raw:
            clean[key] = spec["default"]
            continue
        value = raw[key]
        if isinstance(value, str):
            value = value.strip()
        if value is None or value == "":
            errors[key] = "This field is required."
            continue
        if spec["type"] == "enum":
            if value not in spec["options"]:
                errors[key] = "Choose one of: " + ", ".join(spec["options"]) + "."
            else:
                clean[key] = value
            continue
        if isinstance(value, bool):
            errors[key] = "Enter a number."
            continue
        try:
            num = float(value)
        except (TypeError, ValueError):
            errors[key] = "Enter a number."
            continue
        if not math.isfinite(num):
            errors[key] = "Enter a finite number."
            continue
        if spec["type"] == "int":
            if num != int(num):
                errors[key] = "Enter a whole number."
                continue
            num = int(num)
        if num < spec["min"] or num > spec["max"]:
            errors[key] = f"Enter a value between {spec['min']} and {spec['max']}."
            continue
        clean[key] = num
    if errors:
        raise ValidationError(errors)
    return clean


def activity_emissions(inp: dict[str, Any], data: dict[str, Any], ac_multiplier: float = 1.0) -> dict[str, float]:
    """kg CO2 per person per day for each activity."""
    f = data["factors"]
    a = data["assumptions"]
    grid = f["grid_electricity"]["value"]
    hh = inp["household_size"]
    mode = f["transport"][inp["commute_mode"]]
    share = inp["commute_share"] if mode["private"] else 1
    lpg_kg_day = inp["lpg_cylinders_month"] * a["lpg_cylinder_kg"]["value"] / a["days_per_month"]["value"]
    return {
        "transport": inp["commute_km"] * inp["commute_days"] / 7 * mode["value"] / share,
        "cooling": inp["ac_hours"] * inp["ac_kw"] * ac_multiplier * grid / hh,
        "lighting": inp["bulbs"] * inp["bulb_watts"] / 1000 * inp["light_hours"] * grid / hh,
        "fridge": inp["fridge_kwh_day"] * grid / hh,
        "laundry": inp["wash_loads_week"] / 7 * inp["wash_kwh_load"] * grid / hh,
        "cooking": lpg_kg_day * f["lpg"]["value"] / hh,
        "organic": inp["organic_kg_day"] * f["waste"][inp["organic_disposal"]]["value"] / hh,
        "plastic": inp["plastic_kg_day"] * f["waste"]["plastic_landfill"]["value"] / hh,
    }


def _total(inp, data, ac_multiplier=1.0) -> float:
    return sum(activity_emissions(inp, data, ac_multiplier).values())


def _setpoint_multiplier(inp, data) -> float:
    a = data["assumptions"]
    gap = a["ac_recommended_setpoint"]["value"] - inp["ac_setpoint"]
    return max(0.0, 1 - a["ac_saving_per_degree"]["value"] * gap) if gap > 0 else 1.0


def _candidates(inp: dict[str, Any], data: dict[str, Any]):
    """Yield (id, group, activity, title, detail, modified_inputs, ac_multiplier)."""
    f = data["factors"]
    a = data["assumptions"]
    mode = inp["commute_mode"]
    mode_label = f["transport"][mode]["label"].lower()
    km = inp["commute_km"]
    if f["transport"][mode]["private"] and km > 0 and inp["commute_days"] > 0:
        for target in ("metro", "bus"):
            if f["transport"][target]["value"] < f["transport"][mode]["value"] / inp["commute_share"]:
                yield (
                    f"commute_{target}",
                    "commute",
                    "transport",
                    f"Take the {f['transport'][target]['label'].lower()} instead of your {mode_label}",
                    f"Your {km:g} km commute at {f['transport'][target]['value']} kg/passenger-km "
                    f"instead of {f['transport'][mode]['value']} kg/km"
                    + (f" shared by {inp['commute_share']}" if inp["commute_share"] > 1 else "")
                    + ".",
                    {**inp, "commute_mode": target},
                    1.0,
                )
        if mode in PRIVATE_CARS and inp["commute_share"] < 8:
            yield (
                "commute_carpool",
                "commute",
                "transport",
                "Carpool with one more person",
                f"Splitting the same car trip {inp['commute_share']} → {inp['commute_share'] + 1} ways.",
                {**inp, "commute_share": inp["commute_share"] + 1},
                1.0,
            )
    target_sp = a["ac_recommended_setpoint"]["value"]
    if inp["ac_hours"] > 0 and inp["ac_setpoint"] < target_sp:
        gap = target_sp - inp["ac_setpoint"]
        yield (
            "ac_setpoint",
            "ac_setpoint",
            "cooling",
            f"Set the AC to {target_sp} °C instead of {inp['ac_setpoint']} °C",
            f"About {a['ac_saving_per_degree']['value'] * 100:g}% less AC electricity per degree "
            f"(BEE figure, an upper estimate) x {gap} degrees.",
            inp,
            _setpoint_multiplier(inp, data),
        )
    if inp["ac_hours"] >= 1:
        yield (
            "ac_hour",
            "ac_hours",
            "cooling",
            "Run the AC one hour less each day",
            f"{inp['ac_hours']:g} → {inp['ac_hours'] - 1:g} h/day at {inp['ac_kw']:g} kW.",
            {**inp, "ac_hours": inp["ac_hours"] - 1},
            1.0,
        )
    eff = a["efficient_bulb_watts"]["value"]
    if inp["bulbs"] > 0 and inp["light_hours"] > 0 and inp["bulb_watts"] > eff:
        yield (
            "led_swap",
            "lighting_watts",
            "lighting",
            f"Swap {inp['bulb_watts']:g} W bulbs for {eff} W LEDs",
            f"{inp['bulbs']} bulbs for {inp['light_hours']:g} h/day.",
            {**inp, "bulb_watts": eff},
            1.0,
        )
    if inp["bulbs"] > 0 and inp["light_hours"] >= 1:
        yield (
            "light_hour",
            "lighting_hours",
            "lighting",
            "Switch lights off one hour earlier",
            f"{inp['light_hours']:g} → {inp['light_hours'] - 1:g} h/day for {inp['bulbs']} bulbs.",
            {**inp, "light_hours": inp["light_hours"] - 1},
            1.0,
        )
    if inp["wash_loads_week"] >= 2:
        yield (
            "laundry_full",
            "laundry",
            "laundry",
            "Wash full loads: one load fewer each week",
            f"{inp['wash_loads_week']} → {inp['wash_loads_week'] - 1} loads at {inp['wash_kwh_load']:g} kWh each.",
            {**inp, "wash_loads_week": inp["wash_loads_week"] - 1},
            1.0,
        )
    if inp["organic_kg_day"] > 0 and inp["organic_disposal"] == "organic_landfill":
        yield (
            "compost",
            "organic",
            "organic",
            "Compost food and garden waste",
            f"{inp['organic_kg_day']:g} kg/day at {f['waste']['organic_compost']['value']} kg CO2/kg "
            f"instead of {f['waste']['organic_landfill']['value']} in landfill.",
            {**inp, "organic_disposal": "organic_compost"},
            1.0,
        )
    if inp["plastic_kg_day"] > 0:
        yield (
            "plastic_half",
            "plastic",
            "plastic",
            "Halve plastic waste (refills, reusable bags)",
            f"{inp['plastic_kg_day']:g} → {inp['plastic_kg_day'] / 2:g} kg/day. The 50% is a scenario, not a forecast.",
            {**inp, "plastic_kg_day": inp["plastic_kg_day"] / 2},
            1.0,
        )


def recommendations(inp: dict[str, Any], data: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return (recommendations sorted by saving, combined scenario inputs)."""
    base = _total(inp, data)
    recs = []
    for rid, group, activity, title, detail, mod, mult in _candidates(inp, data):
        saving = base - _total(mod, data, mult)
        if saving <= 1e-9:
            continue
        recs.append(
            {
                "id": rid,
                "group": group,
                "activity": activity,
                "title": title,
                "detail": detail,
                "saving_kg_day": saving,
                "saving_kg_year": saving * 365,
                "saving_pct": saving / base * 100 if base > 0 else 0.0,
                "_mod": mod,
                "_mult": mult,
            }
        )
    recs.sort(key=lambda r: (-r["saving_kg_day"], r["id"]))

    # Combined plan: the best option from each group, applied together.
    plan = dict(inp)
    mult = 1.0
    chosen = set()
    for r in recs:
        if r["group"] in chosen:
            continue
        chosen.add(r["group"])
        r["in_plan"] = True
        if r["id"] == "ac_setpoint":
            mult = r["_mult"]
        else:
            for k, v in r["_mod"].items():
                if v != inp[k]:
                    plan[k] = v
    for r in recs:
        r.setdefault("in_plan", False)
        del r["_mod"], r["_mult"]
    return recs, {"inputs": plan, "ac_multiplier": mult}


def calculate(raw: dict[str, Any] | None, data: dict[str, Any] | None = None) -> dict[str, Any]:
    data = data or load_data()
    inp = validate(raw, data)
    em = activity_emissions(inp, data)
    total = sum(em.values())
    activities = [
        {
            "id": aid,
            "label": label,
            "group": group,
            "kg_day": em[aid],
            "kg_year": em[aid] * 365,
            "share_pct": em[aid] / total * 100 if total > 0 else 0.0,
        }
        for aid, label, group in ACTIVITIES
    ]
    recs, plan = recommendations(inp, data)
    plan_em = activity_emissions(plan["inputs"], data, plan["ac_multiplier"])
    plan_total = sum(plan_em.values())
    t_year = total * 365 / 1000
    return {
        "inputs": inp,
        "activities": activities,
        "total_kg_day": total,
        "total_t_year": t_year,
        "benchmarks": [{**b, "ratio": t_year / b["t_per_year"]} for b in copy.deepcopy(data["benchmarks"])],
        "recommendations": recs,
        "plan": {
            "kg_day": plan_total,
            "t_year": plan_total * 365 / 1000,
            "saving_kg_day": total - plan_total,
            "saving_pct": (total - plan_total) / total * 100 if total > 0 else 0.0,
            "activities": {k: v for k, v in plan_em.items()},
        },
    }
