/*
 * Carbon footprint calculator (browser + Node).
 * Mirrors navigator/calculator.py; tests/test_parity.py checks they agree.
 * All numbers come from data/emission_factors.json.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Calculator = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const ACTIVITIES = [
    ["transport", "Commute", "travel"],
    ["cooling", "Air conditioning", "electricity"],
    ["lighting", "Lighting", "electricity"],
    ["fridge", "Refrigerator", "electricity"],
    ["laundry", "Washing machine", "electricity"],
    ["cooking", "Cooking gas (LPG)", "cooking"],
    ["organic", "Organic waste", "waste"],
    ["plastic", "Plastic waste", "waste"],
  ];
  const PRIVATE_CARS = ["car_petrol", "car_diesel"];

  class ValidationError extends Error {
    constructor(errors) {
      super(Object.entries(errors).map(([k, v]) => `${k}: ${v}`).join("; "));
      this.errors = errors;
    }
  }

  function defaults(data) {
    const out = {};
    for (const [k, s] of Object.entries(data.inputs)) out[k] = s.default;
    return out;
  }

  function validateField(key, value, spec) {
    if (typeof value === "string") value = value.trim();
    if (value === null || value === undefined || value === "") return { error: "This field is required." };
    if (spec.type === "enum") {
      return spec.options.includes(value) ? { value } : { error: `Choose one of: ${spec.options.join(", ")}.` };
    }
    if (typeof value === "boolean") return { error: "Enter a number." };
    const num = typeof value === "number" ? value : Number(value);
    if (Number.isNaN(num)) return { error: "Enter a number." };
    if (!Number.isFinite(num)) return { error: "Enter a finite number." };
    if (spec.type === "int" && !Number.isInteger(num)) return { error: "Enter a whole number." };
    if (num < spec.min || num > spec.max) return { error: `Enter a value between ${spec.min} and ${spec.max}.` };
    return { value: num };
  }

  function validate(raw, data) {
    raw = raw || {};
    const clean = {};
    const errors = {};
    for (const [key, spec] of Object.entries(data.inputs)) {
      if (!(key in raw)) { clean[key] = spec.default; continue; }
      const r = validateField(key, raw[key], spec);
      if (r.error) errors[key] = r.error; else clean[key] = r.value;
    }
    if (Object.keys(errors).length) throw new ValidationError(errors);
    return clean;
  }

  function activityEmissions(inp, data, acMultiplier = 1.0) {
    const f = data.factors, a = data.assumptions;
    const grid = f.grid_electricity.value;
    const hh = inp.household_size;
    const mode = f.transport[inp.commute_mode];
    const share = mode.private ? inp.commute_share : 1;
    const lpgKgDay = inp.lpg_cylinders_month * a.lpg_cylinder_kg.value / a.days_per_month.value;
    return {
      transport: inp.commute_km * inp.commute_days / 7 * mode.value / share,
      cooling: inp.ac_hours * inp.ac_kw * acMultiplier * grid / hh,
      lighting: inp.bulbs * inp.bulb_watts / 1000 * inp.light_hours * grid / hh,
      fridge: inp.fridge_kwh_day * grid / hh,
      laundry: inp.wash_loads_week / 7 * inp.wash_kwh_load * grid / hh,
      cooking: lpgKgDay * f.lpg.value / hh,
      organic: inp.organic_kg_day * f.waste[inp.organic_disposal].value / hh,
      plastic: inp.plastic_kg_day * f.waste.plastic_landfill.value / hh,
    };
  }

  const sum = (obj) => Object.values(obj).reduce((s, v) => s + v, 0);
  const total = (inp, data, m = 1.0) => sum(activityEmissions(inp, data, m));
  const g = (n) => String(Number(n.toPrecision(6)));

  function setpointMultiplier(inp, data) {
    const a = data.assumptions;
    const gap = a.ac_recommended_setpoint.value - inp.ac_setpoint;
    return gap > 0 ? Math.max(0, 1 - a.ac_saving_per_degree.value * gap) : 1.0;
  }

  function candidates(inp, data) {
    const f = data.factors, a = data.assumptions, out = [];
    const mode = inp.commute_mode;
    const modeLabel = f.transport[mode].label.toLowerCase();
    const km = inp.commute_km;
    if (f.transport[mode].private && km > 0 && inp.commute_days > 0) {
      for (const target of ["metro", "bus"]) {
        if (f.transport[target].value < f.transport[mode].value / inp.commute_share) {
          out.push([`commute_${target}`, "commute", "transport",
            `Take the ${f.transport[target].label.toLowerCase()} instead of your ${modeLabel}`,
            `Your ${g(km)} km commute at ${f.transport[target].value} kg/passenger-km instead of ${f.transport[mode].value} kg/km` +
              (inp.commute_share > 1 ? ` shared by ${inp.commute_share}` : "") + ".",
            { ...inp, commute_mode: target }, 1.0]);
        }
      }
      if (PRIVATE_CARS.includes(mode) && inp.commute_share < 8) {
        out.push(["commute_carpool", "commute", "transport", "Carpool with one more person",
          `Splitting the same car trip ${inp.commute_share} → ${inp.commute_share + 1} ways.`,
          { ...inp, commute_share: inp.commute_share + 1 }, 1.0]);
      }
    }
    const targetSp = a.ac_recommended_setpoint.value;
    if (inp.ac_hours > 0 && inp.ac_setpoint < targetSp) {
      const gap = targetSp - inp.ac_setpoint;
      out.push(["ac_setpoint", "ac_setpoint", "cooling", `Set the AC to ${targetSp} °C instead of ${inp.ac_setpoint} °C`,
        `About ${g(a.ac_saving_per_degree.value * 100)}% less AC electricity per degree (BEE figure, an upper estimate) x ${gap} degrees.`,
        inp, setpointMultiplier(inp, data)]);
    }
    if (inp.ac_hours >= 1) {
      out.push(["ac_hour", "ac_hours", "cooling", "Run the AC one hour less each day",
        `${g(inp.ac_hours)} → ${g(inp.ac_hours - 1)} h/day at ${g(inp.ac_kw)} kW.`,
        { ...inp, ac_hours: inp.ac_hours - 1 }, 1.0]);
    }
    const eff = a.efficient_bulb_watts.value;
    if (inp.bulbs > 0 && inp.light_hours > 0 && inp.bulb_watts > eff) {
      out.push(["led_swap", "lighting_watts", "lighting", `Swap ${g(inp.bulb_watts)} W bulbs for ${eff} W LEDs`,
        `${inp.bulbs} bulbs for ${g(inp.light_hours)} h/day.`, { ...inp, bulb_watts: eff }, 1.0]);
    }
    if (inp.bulbs > 0 && inp.light_hours >= 1) {
      out.push(["light_hour", "lighting_hours", "lighting", "Switch lights off one hour earlier",
        `${g(inp.light_hours)} → ${g(inp.light_hours - 1)} h/day for ${inp.bulbs} bulbs.`,
        { ...inp, light_hours: inp.light_hours - 1 }, 1.0]);
    }
    if (inp.wash_loads_week >= 2) {
      out.push(["laundry_full", "laundry", "laundry", "Wash full loads: one load fewer each week",
        `${inp.wash_loads_week} → ${inp.wash_loads_week - 1} loads at ${g(inp.wash_kwh_load)} kWh each.`,
        { ...inp, wash_loads_week: inp.wash_loads_week - 1 }, 1.0]);
    }
    if (inp.organic_kg_day > 0 && inp.organic_disposal === "organic_landfill") {
      out.push(["compost", "organic", "organic", "Compost food and garden waste",
        `${g(inp.organic_kg_day)} kg/day at ${f.waste.organic_compost.value} kg CO2/kg instead of ${f.waste.organic_landfill.value} in landfill.`,
        { ...inp, organic_disposal: "organic_compost" }, 1.0]);
    }
    if (inp.plastic_kg_day > 0) {
      out.push(["plastic_half", "plastic", "plastic", "Halve plastic waste (refills, reusable bags)",
        `${g(inp.plastic_kg_day)} → ${g(inp.plastic_kg_day / 2)} kg/day. The 50% is a scenario, not a forecast.`,
        { ...inp, plastic_kg_day: inp.plastic_kg_day / 2 }, 1.0]);
    }
    return out;
  }

  function recommendations(inp, data) {
    const base = total(inp, data);
    const recs = [];
    for (const [id, group, activity, title, detail, mod, mult] of candidates(inp, data)) {
      const saving = base - total(mod, data, mult);
      if (saving <= 1e-9) continue;
      recs.push({ id, group, activity, title, detail,
        saving_kg_day: saving, saving_kg_year: saving * 365,
        saving_pct: base > 0 ? saving / base * 100 : 0.0, _mod: mod, _mult: mult });
    }
    recs.sort((x, y) => (y.saving_kg_day - x.saving_kg_day) || (x.id < y.id ? -1 : x.id > y.id ? 1 : 0));
    const plan = { ...inp };
    let mult = 1.0;
    const chosen = new Set();
    for (const r of recs) {
      if (chosen.has(r.group)) continue;
      chosen.add(r.group);
      r.in_plan = true;
      if (r.id === "ac_setpoint") mult = r._mult;
      else for (const [k, v] of Object.entries(r._mod)) if (v !== inp[k]) plan[k] = v;
    }
    for (const r of recs) { if (r.in_plan === undefined) r.in_plan = false; delete r._mod; delete r._mult; }
    return [recs, { inputs: plan, ac_multiplier: mult }];
  }

  function calculate(raw, data) {
    const inp = validate(raw, data);
    const em = activityEmissions(inp, data);
    const tot = sum(em);
    const activities = ACTIVITIES.map(([id, label, group]) => ({
      id, label, group, kg_day: em[id], kg_year: em[id] * 365,
      share_pct: tot > 0 ? em[id] / tot * 100 : 0.0,
    }));
    const [recs, plan] = recommendations(inp, data);
    const planEm = activityEmissions(plan.inputs, data, plan.ac_multiplier);
    const planTotal = sum(planEm);
    const tYear = tot * 365 / 1000;
    return {
      inputs: inp,
      activities,
      total_kg_day: tot,
      total_t_year: tYear,
      benchmarks: data.benchmarks.map((b) => ({ ...b, ratio: tYear / b.t_per_year })),
      recommendations: recs,
      plan: {
        kg_day: planTotal,
        t_year: planTotal * 365 / 1000,
        saving_kg_day: tot - planTotal,
        saving_pct: tot > 0 ? (tot - planTotal) / tot * 100 : 0.0,
        activities: planEm,
      },
    };
  }

  return { ACTIVITIES, ValidationError, defaults, validate, validateField, activityEmissions, calculate };
});
