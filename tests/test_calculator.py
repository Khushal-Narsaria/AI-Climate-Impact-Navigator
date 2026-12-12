import math

import pytest

from navigator import ValidationError, calculate, validate
from navigator.calculator import activity_emissions, defaults

GRID = 0.716


def zero_inputs(data, **over):
    inp = defaults(data)
    inp.update(
        commute_km=0,
        ac_hours=0,
        bulbs=0,
        fridge_kwh_day=0,
        wash_loads_week=0,
        lpg_cylinders_month=0,
        organic_kg_day=0,
        plastic_kg_day=0,
        household_size=1,
    )
    inp.update(over)
    return inp


def by_id(result, rid):
    return next(r for r in result["recommendations"] if r["id"] == rid)


# --- data file integrity -------------------------------------------------


def test_every_factor_has_a_known_source(data):
    f = data["factors"]
    rows = [*f["transport"].values(), f["grid_electricity"], f["lpg"], *f["waste"].values()]
    rows += list(data["assumptions"].values()) + data["benchmarks"]
    for row in rows:
        assert row["source"] in data["sources"], row


def test_cited_values_match_their_sources(data):
    assert data["factors"]["grid_electricity"]["value"] == GRID  # CEA v19, FY 2022-23
    # IPCC 2006: 63,100 kg CO2/TJ x 47.3 TJ/Gg -> kg CO2 per kg LPG
    assert data["factors"]["lpg"]["value"] == pytest.approx(63.1 * 0.0473, abs=1e-3)


def test_transport_and_waste_values_match_repo_csv(data):
    csv = {}
    with open("Datasets/Activity-Based_Emissions.csv", encoding="utf-8") as fh:
        next(fh)
        for line in fh:
            name, _, value, _ = line.strip().split(",")
            csv[name] = float(value)
    t, w = data["factors"]["transport"], data["factors"]["waste"]
    assert t["car_petrol"]["value"] == csv["Car (Petrol)"]
    assert t["car_diesel"]["value"] == csv["Car (Diesel)"]
    assert t["bike_petrol"]["value"] == csv["Bike (Petrol)"]
    assert t["bus"]["value"] == csv["Public Bus"]
    assert t["metro"]["value"] == csv["Metro (Electric)"]
    assert w["organic_landfill"]["value"] == csv["Organic Waste (Landfill)"]
    assert w["organic_compost"]["value"] == csv["Organic Waste (Composted)"]
    assert w["plastic_landfill"]["value"] == csv["Plastic Waste (Landfill)"]


def test_defaults_are_valid(data):
    assert validate({}, data) == defaults(data)


# --- per-activity maths --------------------------------------------------


def test_commute(data):
    inp = zero_inputs(data, commute_km=20, commute_days=7, commute_mode="car_petrol")
    assert activity_emissions(inp, data)["transport"] == pytest.approx(20 * 0.271)
    inp.update(commute_days=5, commute_share=2)
    assert activity_emissions(inp, data)["transport"] == pytest.approx(20 * 5 / 7 * 0.271 / 2)


def test_sharing_does_not_apply_to_public_transport(data):
    inp = zero_inputs(data, commute_km=10, commute_days=7, commute_mode="bus", commute_share=4)
    assert activity_emissions(inp, data)["transport"] == pytest.approx(10 * 0.089)


def test_all_electricity_uses_one_grid_factor(data):
    inp = zero_inputs(
        data,
        ac_hours=2,
        ac_kw=1.5,
        bulbs=4,
        bulb_watts=10,
        light_hours=5,
        fridge_kwh_day=1.0,
        wash_loads_week=7,
        wash_kwh_load=0.5,
    )
    em = activity_emissions(inp, data)
    assert em["cooling"] == pytest.approx(3.0 * GRID)
    assert em["lighting"] == pytest.approx(0.2 * GRID)
    assert em["fridge"] == pytest.approx(1.0 * GRID)
    assert em["laundry"] == pytest.approx(0.5 * GRID)


def test_lpg(data):
    inp = zero_inputs(data, lpg_cylinders_month=1)
    expected = 14.2 / 30.4375 * 2.985
    assert activity_emissions(inp, data)["cooking"] == pytest.approx(expected)


def test_household_items_are_split_per_person(data):
    one = zero_inputs(data, fridge_kwh_day=2, organic_kg_day=1, lpg_cylinders_month=1, commute_km=10)
    four = {**one, "household_size": 4}
    e1, e4 = activity_emissions(one, data), activity_emissions(four, data)
    for k in ("fridge", "organic", "cooking"):
        assert e4[k] == pytest.approx(e1[k] / 4)
    assert e4["transport"] == e1["transport"]


def test_total_and_shares(data):
    r = calculate({}, data)
    assert r["total_kg_day"] == pytest.approx(sum(a["kg_day"] for a in r["activities"]))
    assert sum(a["share_pct"] for a in r["activities"]) == pytest.approx(100)
    assert r["total_t_year"] == pytest.approx(r["total_kg_day"] * 365 / 1000)
    india = next(b for b in r["benchmarks"] if b["id"] == "india")
    assert india["ratio"] == pytest.approx(r["total_t_year"] / 2.19)


def test_zero_footprint_has_no_recommendations(data):
    r = calculate(zero_inputs(data), data)
    assert r["total_kg_day"] == 0
    assert r["recommendations"] == []
    assert r["plan"]["saving_kg_day"] == 0


# --- recommendations are proportional to inputs ---------------------------


def test_metro_saving_is_exact(data):
    r = calculate(zero_inputs(data, commute_km=30, commute_days=7, commute_mode="car_diesel"), data)
    assert by_id(r, "commute_metro")["saving_kg_day"] == pytest.approx(30 * (0.239 - 0.048))


@pytest.mark.parametrize(
    "rid,field",
    [
        ("commute_metro", "commute_km"),
        ("compost", "organic_kg_day"),
        ("plastic_half", "plastic_kg_day"),
        ("ac_setpoint", "ac_kw"),
    ],
)
def test_savings_scale_with_usage(data, rid, field):
    base = defaults(data)
    small = calculate(base, data)
    big = calculate({**base, field: base[field] * 2}, data)
    assert by_id(big, rid)["saving_kg_day"] == pytest.approx(2 * by_id(small, rid)["saving_kg_day"])


def test_ac_setpoint_uses_bee_6_percent_per_degree(data):
    inp = zero_inputs(data, ac_hours=8, ac_kw=1.5, ac_setpoint=21)
    r = calculate(inp, data)
    assert by_id(r, "ac_setpoint")["saving_kg_day"] == pytest.approx(8 * 1.5 * GRID * 0.06 * 3)
    assert not any(x["id"] == "ac_setpoint" for x in calculate({**inp, "ac_setpoint": 24}, data)["recommendations"])


def test_irrelevant_tips_are_not_shown(data):
    r = calculate(
        zero_inputs(data, commute_km=10, commute_mode="metro", organic_kg_day=1, organic_disposal="organic_compost"),
        data,
    )
    ids = {x["id"] for x in r["recommendations"]}
    assert not ids & {"commute_metro", "commute_bus", "commute_carpool", "compost"}


def test_plan_counts_only_one_commute_option(data):
    r = calculate({}, data)
    commute = [x for x in r["recommendations"] if x["group"] == "commute"]
    assert len(commute) == 3
    assert sum(x["in_plan"] for x in commute) == 1
    assert commute[0]["in_plan"] and commute[0]["id"] == "commute_metro"
    # Plan saving is less than the naive sum of every tip.
    naive = sum(x["saving_kg_day"] for x in r["recommendations"])
    assert r["plan"]["saving_kg_day"] < naive
    assert 0 < r["plan"]["kg_day"] < r["total_kg_day"]


def test_plan_combines_ac_hours_and_setpoint_without_double_counting(data):
    inp = zero_inputs(data, ac_hours=6, ac_kw=1.5, ac_setpoint=22)
    r = calculate(inp, data)
    expected_after = 5 * 1.5 * GRID * (1 - 0.06 * 2)
    assert r["plan"]["kg_day"] == pytest.approx(expected_after)


def test_recommendations_sorted_by_saving(data):
    recs = calculate({}, data)["recommendations"]
    savings = [x["saving_kg_day"] for x in recs]
    assert savings == sorted(savings, reverse=True)


# --- validation ------------------------------------------------------------


@pytest.mark.parametrize(
    "field,value,msg",
    [
        ("commute_km", "", "required"),
        ("commute_km", "   ", "required"),
        ("commute_km", None, "required"),
        ("commute_km", "abc", "number"),
        ("commute_km", -1, "between"),
        ("commute_km", 501, "between"),
        ("ac_hours", 25, "between"),
        ("household_size", 0, "between"),
        ("household_size", 2.5, "whole"),
        ("commute_mode", "rocket", "Choose"),
        ("commute_km", "nan", "finite"),
        ("commute_km", "inf", "finite"),
        ("commute_km", True, "number"),
    ],
)
def test_invalid_inputs_are_rejected(data, field, value, msg):
    with pytest.raises(ValidationError) as exc:
        validate({field: value}, data)
    assert msg in exc.value.errors[field]


def test_numeric_strings_are_accepted(data):
    clean = validate({"commute_km": " 12.5 ", "household_size": "4"}, data)
    assert clean["commute_km"] == 12.5
    assert clean["household_size"] == 4 and isinstance(clean["household_size"], int)


def test_non_object_rejected(data):
    with pytest.raises(ValidationError):
        validate([1, 2], data)


def test_results_are_finite(data):
    r = calculate({"commute_km": 500, "ac_hours": 24, "ac_kw": 6, "household_size": 20}, data)
    assert math.isfinite(r["total_kg_day"]) and r["total_kg_day"] > 0
