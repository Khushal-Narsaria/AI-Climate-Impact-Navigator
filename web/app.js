/* UI for the calculator. All maths lives in calculator.js. */
(function () {
  "use strict";
  const C = window.Calculator;
  const $ = (id) => document.getElementById(id);
  const COLORS = {
    transport: "var(--c-transport)", cooling: "var(--c-cooling)", lighting: "var(--c-lighting)",
    fridge: "var(--c-fridge)", laundry: "var(--c-laundry)", cooking: "var(--c-cooking)",
    organic: "var(--c-organic)", plastic: "var(--c-plastic)",
  };
  const GROUPS = [
    ["travel", "Getting around"],
    ["home", "Home energy"],
    ["waste", "Household waste"],
  ];
  const fmt = (n, d = 2) => Number(n).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  let DATA = null;
  let serverAvailable = false;
  let serverTimer = null;

  function optionLabel(key, opt) {
    if (key === "commute_mode") return DATA.factors.transport[opt].label;
    if (key === "organic_disposal") return opt === "organic_compost" ? "Compost" : "Landfill / municipal bin";
    return opt;
  }

  function buildForm() {
    const host = $("fields");
    host.innerHTML = "";
    for (const [group, title] of GROUPS) {
      const fs = document.createElement("fieldset");
      fs.className = "group";
      fs.innerHTML = `<legend>${title}</legend>`;
      const grid = document.createElement("div");
      grid.className = "field-grid";
      for (const [key, spec] of Object.entries(DATA.inputs)) {
        if (spec.group !== group) continue;
        const help = spec.help ? `<p class="help" id="${key}-help">${esc(spec.help)}</p>` : "";
        const describedBy = `${spec.help ? key + "-help " : ""}${key}-err`;
        let control;
        if (spec.type === "enum") {
          control = `<fieldset class="chips wide" aria-describedby="${describedBy}"><legend class="field-label">${esc(spec.label)}</legend><div class="chip-row">` +
            spec.options.map((o) => `<label class="chip"><input type="radio" name="${key}" value="${o}"><span>${esc(optionLabel(key, o))}</span></label>`).join("") +
            `</div>${help}<p class="err" id="${key}-err"></p></fieldset>`;
        } else {
          const step = spec.type === "int" ? 1 : (spec.step || "any");
          control = `<div class="field"><label class="field-label" for="${key}">${esc(spec.label)}</label>` +
            `<div class="input-wrap"><input id="${key}" name="${key}" type="number" inputmode="decimal" min="${spec.min}" max="${spec.max}" step="${step}" required aria-describedby="${describedBy}">` +
            `<span class="suffix">${esc(spec.unit || "")}</span></div>${help}<p class="err" id="${key}-err"></p></div>`;
        }
        grid.insertAdjacentHTML("beforeend", control);
      }
      fs.appendChild(grid);
      host.appendChild(fs);
    }
  }

  function readForm() {
    const form = $("form");
    const raw = {};
    for (const [key, spec] of Object.entries(DATA.inputs)) {
      if (spec.type === "enum") {
        const el = form.querySelector(`input[name="${key}"]:checked`);
        raw[key] = el ? el.value : "";
      } else {
        raw[key] = form.elements[key].value;
      }
    }
    return raw;
  }

  function writeForm(values) {
    const form = $("form");
    for (const [key, spec] of Object.entries(DATA.inputs)) {
      const v = values[key];
      if (spec.type === "enum") {
        form.querySelectorAll(`input[name="${key}"]`).forEach((el) => { el.checked = el.value === v; });
      } else {
        form.elements[key].value = v;
      }
    }
  }

  function showErrors(errors) {
    for (const key of Object.keys(DATA.inputs)) {
      const msg = errors[key] || "";
      $(`${key}-err`).textContent = msg;
      const input = document.getElementById(key);
      if (input) input.setAttribute("aria-invalid", msg ? "true" : "false");
    }
    const n = Object.keys(errors).length;
    const sum = $("error-summary");
    sum.hidden = n === 0;
    sum.textContent = n ? `${n} field${n > 1 ? "s need" : " needs"} attention. Results show the last valid entry.` : "";
    document.querySelector(".results").classList.toggle("stale", n > 0);
  }

  function render(r) {
    $("total-day").textContent = fmt(r.total_kg_day);
    $("total-year").textContent = fmt(r.total_t_year);
    $("peek-total").textContent = fmt(r.total_kg_day);

    const acts = r.activities.filter((a) => a.kg_day > 0);
    $("stack").innerHTML = acts.map((a) =>
      `<span style="flex-grow:${a.kg_day};background:${COLORS[a.id]}" title="${esc(a.label)}: ${fmt(a.share_pct, 0)}%"></span>`).join("");
    const sorted = [...r.activities].sort((a, b) => b.kg_day - a.kg_day);
    const max = Math.max(...sorted.map((a) => a.kg_day), 1e-9);
    $("legend").innerHTML = sorted.map((a) => `
      <li>
        <span class="dot" style="background:${COLORS[a.id]}" aria-hidden="true"></span>
        <span class="lg-name">${esc(a.label)}</span>
        <span class="lg-bar" aria-hidden="true"><span style="width:${(a.kg_day / max) * 100}%;background:${COLORS[a.id]}"></span></span>
        <span class="lg-val">${fmt(a.kg_day)} kg <small>${fmt(a.share_pct, 0)}%</small></span>
      </li>`).join("");

    const rows = [
      { label: "You, today", t: r.total_t_year, cls: "you" },
      { label: "You, with the plan", t: r.plan.t_year, cls: "plan" },
      ...r.benchmarks.map((b) => ({ label: b.label, t: b.t_per_year, cls: "ref" })),
    ];
    const bmax = Math.max(...rows.map((x) => x.t)) * 1.05;
    $("bench").innerHTML = rows.map((x) => `
      <div class="bench-row ${x.cls}">
        <span class="b-label">${esc(x.label)}</span>
        <span class="b-track" aria-hidden="true"><span style="width:${(x.t / bmax) * 100}%"></span></span>
        <span class="b-val">${fmt(x.t)} t</span>
      </div>`).join("");

    if (!r.recommendations.length) {
      $("plan").textContent = "";
      $("recs").innerHTML = `<li class="empty">Nothing left to suggest from these inputs. Your covered activities are already at their lowest modelled level.</li>`;
    } else {
      $("plan").innerHTML = `Combined plan: <strong>−${fmt(r.plan.saving_kg_day)} kg/day</strong> (${fmt(r.plan.saving_pct, 0)}%), about ${fmt(r.plan.saving_kg_day * 365, 0)} kg a year.`;
      const top = r.recommendations[0].saving_kg_day;
      $("recs").innerHTML = r.recommendations.map((x) => `
        <li class="rec ${x.in_plan ? "" : "alt"}">
          <div class="rec-top">
            <span class="dot" style="background:${COLORS[x.activity]}" aria-hidden="true"></span>
            <h3>${esc(x.title)}</h3>
            <span class="saving">−${fmt(x.saving_kg_day)} kg/day</span>
          </div>
          <p>${esc(x.detail)} ${fmt(x.saving_kg_year, 0)} kg a year, ${fmt(x.saving_pct, 1)}% of your total.${x.in_plan ? "" : " <em>Alternative to a bigger option above, so not counted twice in the plan.</em>"}</p>
          <span class="rec-bar" aria-hidden="true"><span style="width:${(x.saving_kg_day / top) * 100}%"></span></span>
        </li>`).join("");
    }
  }

  function updateHash(values) {
    const params = new URLSearchParams();
    for (const [k, spec] of Object.entries(DATA.inputs)) if (values[k] !== spec.default) params.set(k, values[k]);
    const h = params.toString();
    history.replaceState(null, "", h ? `#${h}` : location.pathname + location.search);
  }

  function fromHash() {
    const values = C.defaults(DATA);
    const params = new URLSearchParams(location.hash.slice(1));
    for (const [k, spec] of Object.entries(DATA.inputs)) {
      if (!params.has(k)) continue;
      const r = C.validateField(k, params.get(k), spec);
      if (!r.error) values[k] = r.value;
    }
    return values;
  }

  function serverCheck(raw, local) {
    if (!serverAvailable) return;
    clearTimeout(serverTimer);
    serverTimer = setTimeout(async () => {
      const el = $("server-check");
      try {
        const res = await fetch("api/calculate", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(raw) });
        const body = await res.json();
        el.hidden = false;
        if (!res.ok) { el.textContent = `Server rejected the input: ${Object.values(body.fields || {}).join(" ") || body.error}`; return; }
        const same = Math.abs(body.total_kg_day - local.total_kg_day) < 1e-9;
        el.textContent = same
          ? `Flask API check: the server computed the same ${fmt(body.total_kg_day, 4)} kg/day.`
          : `Flask API check: server says ${fmt(body.total_kg_day, 4)} kg/day, browser says ${fmt(local.total_kg_day, 4)}.`;
      } catch {
        el.hidden = false;
        el.textContent = "Flask API check unavailable (server not reachable).";
      }
    }, 400);
  }

  function recalc() {
    const raw = readForm();
    try {
      const r = C.calculate(raw, DATA);
      showErrors({});
      render(r);
      updateHash(r.inputs);
      serverCheck(raw, r);
    } catch (e) {
      if (e instanceof C.ValidationError) showErrors(e.errors);
      else throw e;
    }
  }

  function renderSources() {
    const f = DATA.factors;
    const rows = [
      ...Object.values(f.transport),
      f.grid_electricity, f.lpg,
      ...Object.values(f.waste),
    ];
    $("factor-rows").innerHTML = rows.map((x) => {
      const s = DATA.sources[x.source];
      const flag = x.source === "repo_csv" ? ' <span class="tag warn">unverified</span>' : x.source === "assumption" ? ' <span class="tag">assumption</span>' : ' <span class="tag ok">cited</span>';
      return `<tr><td>${esc(x.label)}</td><td class="num">${x.value}</td><td>${esc(x.unit)}</td><td>${esc(s.publisher)}${flag}</td></tr>`;
    }).join("");
    $("source-list").innerHTML = Object.entries(DATA.sources).filter(([id]) => id !== "assumption").map(([, s]) => {
      const link = /^https?:/.test(s.url) ? `<a href="${esc(s.url)}" rel="noopener">${esc(s.title)}</a>` : esc(s.title);
      return `<li>${link}. ${esc(s.publisher)}, ${s.year}. <span class="muted">${esc(s.note)}</span></li>`;
    }).join("");
  }

  async function detectServer() {
    try {
      const res = await fetch("api/health", { cache: "no-store" });
      serverAvailable = res.ok && (await res.json()).status === "ok";
    } catch { serverAvailable = false; }
    $("mode").textContent = serverAvailable ? "Flask API connected" : "Static · runs in your browser";
    $("mode").classList.add(serverAvailable ? "on" : "off");
  }

  async function init() {
    try {
      const res = await fetch("data/emission_factors.json");
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      DATA = await res.json();
    } catch (e) {
      $("fields").innerHTML = `<p class="error-summary">Could not load the emission factors (${esc(e.message)}). Reload the page to try again.</p>`;
      $("mode").textContent = "Data failed to load";
      return;
    }
    buildForm();
    renderSources();
    writeForm(fromHash());
    $("form").addEventListener("input", recalc);
    $("form").addEventListener("change", recalc);
    $("form").addEventListener("submit", (e) => { e.preventDefault(); recalc(); });
    $("reset").addEventListener("click", () => { writeForm(C.defaults(DATA)); recalc(); });
    $("share").addEventListener("click", async () => {
      const btn = $("share");
      try { await navigator.clipboard.writeText(location.href); btn.textContent = "Link copied"; }
      catch { btn.textContent = "Copy the address bar"; }
      setTimeout(() => { btn.textContent = "Copy link"; }, 1800);
    });
    const peek = $("peek");
    if ("IntersectionObserver" in window) {
      new IntersectionObserver((entries) => { peek.hidden = entries.some((e) => e.isIntersecting); })
        .observe(document.querySelector(".total"));
    }
    await detectServer();
    recalc();
  }

  init();
})();
