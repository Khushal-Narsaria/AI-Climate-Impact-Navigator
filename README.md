# Climate Impact Navigator

[**Open calculator ↗**](https://khushal-narsaria.github.io/AI-Climate-Impact-Navigator/) · [Run locally](#run-locally) · [Architecture](#architecture) · [Portfolio](https://khushal-narsaria.github.io/)

Try changing the commute distance, then switch from driving to the metro. The breakdown shows how much of the daily estimate comes from travel, electricity and waste.

[![CI](https://github.com/Khushal-Narsaria/AI-Climate-Impact-Navigator/actions/workflows/ci.yml/badge.svg)](https://github.com/Khushal-Narsaria/AI-Climate-Impact-Navigator/actions/workflows/ci.yml)
[![Pages](https://github.com/Khushal-Narsaria/AI-Climate-Impact-Navigator/actions/workflows/pages.yml/badge.svg)](https://github.com/Khushal-Narsaria/AI-Climate-Impact-Navigator/actions/workflows/pages.yml)
![License: MIT](https://img.shields.io/badge/license-MIT-9cc787)

A household carbon-footprint calculator for India. You describe a typical day (commute, AC, lighting, fridge, washing machine, cooking gas, waste) and it shows kg CO2 per person per day for each activity, how that compares with per-capita benchmarks, and which changes would cut it the most. **Every saving is recalculated from your own inputs**: switch your 18 km petrol-car commute to the metro and the saving is 18 × 5/7 × (0.271 − 0.048) kg, not a fixed tip.

The hosted calculator runs entirely in your browser.

![Calculator with results](docs/screenshots/desktop.png)

| Mobile (375 px) | Tablet (768 px) | Inline validation |
| :---: | :---: | :---: |
| ![Mobile](docs/screenshots/mobile.png) | ![Tablet](docs/screenshots/tablet.png) | ![Validation](docs/screenshots/validation.png) |

Full page: [docs/screenshots/overview.png](docs/screenshots/overview.png) · sources table: [docs/screenshots/sources.png](docs/screenshots/sources.png)

## Features

- **Live recalculation.** Results, charts and recommendations update as you type. No submit button and no page reload.
- **One cited data file.** `data/emission_factors.json` holds every factor, its unit and its source. Both the browser and the Flask API read it.
- **Per-person maths.** Electricity, cooking gas and waste are divided by household size. The commute isn't, and it is divided by the number of people sharing a car or bike.
- **Proportional recommendations.** Each option changes one input (commute mode, AC set-point, hours, bulb wattage, loads, composting, plastic) and the calculator runs again. Options that compete, such as metro, bus and carpool, are grouped so the combined plan never double-counts them.
- **Benchmarks.** Your annual figure next to India's and the world's per-capita CO2 and the 1.5 °C lifestyle target for 2030, with a note that these are not like-for-like.
- **Validation on both sides.** Inline field errors in the browser. The API returns `400` with per-field messages, never a `500`, for blank, non-numeric, out-of-range or unknown values.
- **Shareable state.** Inputs are kept in the URL hash, so "Copy link" reproduces your scenario.
- **Two ways to run it.** The static site on GitHub Pages, or Flask (`render.yaml` included). When it runs on Flask, the page also asks the API to recompute every scenario and shows whether the result matches.

## Emission factors

| Factor | Value | Source | Status |
| --- | --- | --- | --- |
| Indian grid electricity | 0.716 kg CO2/kWh | CEA CO2 Baseline Database v19.0, FY 2022-23 (weighted average incl. renewables) | cited |
| LPG combustion | 2.985 kg CO2/kg | IPCC 2006 Guidelines, Vol. 2 Ch. 1: 63,100 kg/TJ × 47.3 TJ/Gg | cited |
| AC set-point saving | 6% per °C up to 24 °C | Ministry of Power / BEE (2018). Other analyses put it nearer 4-5% per °C, so this is an upper estimate | cited |
| Car petrol / diesel, motorbike | 0.271 / 0.239 / 0.1 kg CO2/km | `Datasets/Activity-Based_Emissions.csv` | unverified |
| Bus / metro | 0.089 / 0.048 kg CO2/passenger-km | same CSV | unverified |
| Organic waste landfill / compost, plastic landfill | 0.62 / 0.025 / 1.62 kg CO2/kg | same CSV | unverified |
| Appliance defaults (1.5 kW AC, 9 W LED, 0.5 kWh/wash, 1.1 kWh/day fridge, 14.2 kg cylinder) | | editable assumptions | assumption |

Benchmarks: India 2.19 t and World 4.74 t CO2 per person in 2024 (Our World in Data / Global Carbon Budget), and 2.5 t CO2e for 2030 (Hot or Cool Institute, *1.5-Degree Lifestyles*, 2021).

The original README attributes the CSV's transport data to MoRTH, ICCT, DGCA and IPCC, and its waste data to SBM (Urban), MoEFCC and NGT, but no row-level citation was ever recorded. Those values are kept, as the project's own data, and labelled *unverified* in the app. The CSV's per-appliance electricity numbers (AC 0.92, LED 0.08, washing machine 0.5 "per kWh") contradicted each other, since all of them are the same grid electricity. They are replaced by the single CEA grid factor multiplied by each appliance's kWh.

## Architecture

```mermaid
flowchart LR
    D[(data/emission_factors.json<br/>factors · sources · input schema)]
    subgraph Browser
      UI[web/index.html + app.js<br/>form, charts, live updates]
      JS[web/calculator.js<br/>validate · calculate · recommend]
    end
    subgraph Flask["Flask (optional, Render)"]
      API[app.py<br/>/api/calculate · /api/factors · /api/health]
      PY[navigator/calculator.py]
    end
    D --> JS
    D --> PY
    UI --> JS
    UI -. when served by Flask: cross-check .-> API
    API --> PY
    T[tests/test_parity.py] -. 200 random cases must match .-> JS
    T -.-> PY
```

The calculator is written twice, in Python for the API and in JavaScript so the static site needs no server. `tests/test_parity.py` runs both on 200 random inputs plus invalid ones, and checks that totals, per-activity values, recommendation order, savings and text are identical.

### API

```bash
curl -X POST http://localhost:5000/api/calculate \
  -H 'Content-Type: application/json' \
  -d '{"commute_mode": "car_petrol", "commute_km": 18, "household_size": 3}'
```

Missing fields take the defaults listed in `data/emission_factors.json`. Invalid fields give `400 {"error": "Invalid input.", "fields": {"commute_km": "Enter a value between 0 and 500."}}`.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python app.py                         # http://localhost:5000  (PORT=8000 python app.py to change)
```

Static version only: `bash scripts/build_site.sh && python -m http.server -d _site 8000`.

Environment variables (see `.env.example`, none are secret): `PORT`, `FLASK_DEBUG`.

## Tests

```bash
pytest -v            # 50 tests: calculator maths, data-file integrity, validation, API, Python/JS parity (needs Node)
ruff check . && ruff format --check .
```

Screenshots and the browser journey (switch to metro, blank-field error, no console errors, no horizontal overflow at 375/768/1280 px):

```bash
npm install && npx playwright install chromium
python app.py &   # or serve _site/
BASE_URL=http://localhost:5000/ npm run screenshots
```

CI (`.github/workflows/ci.yml`) runs lint, the tests, the static build and a gunicorn smoke test. `pages.yml` deploys `_site/` to GitHub Pages on every push to `main`.

## Deploy

- **GitHub Pages**: automatic via Actions (static, browser-side calculation).
- **Render**: `render.yaml` defines a free web service (`gunicorn app:app`, health check `/api/health`). It is prepared, not deployed.

## Limitations

- It covers only part of a lifestyle footprint. Food, flights, shopping, other appliances and second homes are out of scope, which is why the benchmarks are context rather than a score.
- The grid factor is CO2 at generation. It leaves out transmission losses and methane/N2O, so real electricity emissions are somewhat higher.
- The transport and waste factors are unverified (see above). The 50% plastic cut and "one hour less" options are scenarios, not forecasts.
- There is no machine learning. An earlier version described a pickled dictionary as an "ML model". It has been removed, and the notebook is kept in [`legacy/`](legacy/README.md) with an explanation.

## Project structure

```
app.py                      Flask server and JSON API
navigator/calculator.py     Python calculator (validation, emissions, recommendations)
web/                        single-page app: index.html, styles.css, app.js, calculator.js
data/emission_factors.json  every factor, source, assumption, benchmark and input rule
Datasets/                   original emission-factor CSV (transport and waste values)
tests/                      pytest: maths, API, parity
scripts/                    build_site.sh (Pages), screenshots.mjs (Playwright)
legacy/                     original notebook and fixed-reduction CSV, kept for history
```

## Credits

Original project and dataset by Khushal Narsaria. Emission data from the Central Electricity Authority, the IPCC, the Bureau of Energy Efficiency, Our World in Data / Global Carbon Project and the Hot or Cool Institute, as cited above. Fonts: Fraunces and Inter (Google Fonts, SIL OFL).

## Author

**Khushal Narsaria** · [GitHub](https://github.com/Khushal-Narsaria) · [Portfolio](https://khushal-narsaria.github.io/)

MIT licensed, see [LICENSE](LICENSE).
