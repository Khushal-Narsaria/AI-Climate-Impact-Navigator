# AI-Driven Climate Impact Navigator 🌍

![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-charts-3f4f75?logo=plotly&logoColor=white)
![Bootstrap](https://img.shields.io/badge/Bootstrap-5-7952b3?logo=bootstrap&logoColor=white)

👤 **Portfolio:** [khushal-narsaria.github.io](https://khushal-narsaria.github.io/)

A Flask web app that estimates your **daily carbon footprint** from everyday activities (commute, AC, lighting, laundry, waste), flags the activities that are above acceptable levels, and gives **personalised recommendations** with the CO₂ you would save. The results are shown as interactive Plotly charts. The emission data is focused on India.

![Landing page](docs/screenshots/home.jpg)

| Carbon footprint calculator | Recommendations and charts |
| :---: | :---: |
| ![Calculator form](docs/screenshots/calculator.png) | ![Results page](docs/screenshots/results.png) |

## Features

- **Carbon footprint calculator:** one short form covering transport, energy and waste.
- **Per-activity emissions:** each answer is converted to kg CO₂/day using emission factors.
- **Threshold analysis:** activities above an acceptable daily level are flagged.
- **Recommendations:** each flagged activity gets a practical tip and its expected CO₂ reduction, plus a total "goal" footprint.
- **Interactive charts:** current vs recommended emissions per activity, and current vs goal total.

## How it works

```
form inputs ─► emissions per activity = amount × emission factor (kg CO2/day)
            ─► compare with acceptable level per activity
            ─► activities above the level ─► recommendation + expected reduction
            ─► totals (current, reduction, goal) ─► Plotly bar + line charts
```

| Activity | Input | Emission factor | Acceptable level |
| --- | --- | --- | --- |
| Transportation | km/day by mode | 0.02–0.15 kg/km (Metro → Diesel car) | 5.0 kg |
| AC usage | hours/day | 1.2 kg/hour | 3.0 kg |
| Lighting | LED hours/day | 0.01 kg/hour | 1.0 kg |
| Washing machine | uses/week | 0.5 kg/use | 2.0 kg |
| Organic waste | kg/day | 0.1 kg/kg | 1.0 kg |
| Plastic waste | kg/day | 0.2 kg/kg | 1.5 kg |

The recommendation for each activity and its expected reduction are stored in `recommendations_model.pkl`, which the notebook `IBM FINAL ML MODEL.ipynb` exports. The notebook also covers the data cleaning, encoding and scaling of the datasets below.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py                    # http://localhost:5000
```

Use `PORT=8000 python app.py` to pick another port, or `FLASK_DEBUG=1` for auto-reload.

## Project structure

```
app.py                         Flask app: routes, emission calculation, charts
recommendations_model.pkl      recommendation + expected reduction per activity
templates/
  climate_navigator.html       landing page, about, calculator form, contact
  recommendations.html         results list and Plotly charts
Datasets/
  Activity-Based_Emissions.csv emission factors per activity
  final_recommendations.csv    recommendations with expected reductions
IBM FINAL ML MODEL.ipynb       data preparation and model export
docs/screenshots/              images used in this README
```

## Datasets

The data behind the emission calculations was collected from these sources:

1. **Transportation:** Ministry of Road Transport and Highways (MoRTH) and its CNG bus emissions data; the International Council on Clean Transportation (ICCT) emission standards report; the Directorate General of Civil Aviation (DGCA) and the IPCC aviation report.
2. **Energy consumption:** Central Electricity Authority (national power grid data); Bureau of Energy Efficiency (BEE); Ministry of Power (MoP).
3. **Waste management:** Swachh Bharat Mission (Urban); Ministry of Environment, Forest and Climate Change (MoEFCC); National Green Tribunal (NGT) reports.

## Recent fixes

- The results page showed **"N/A"** for every expected reduction, because a line break had split the template key. It now shows the real value.
- Numbers are rounded to 2 decimals (they used to print as `7.199999999999999`).
- Upgraded Plotly.js from the frozen `plotly-latest` (v1.58) to 2.35. The charts now use the site's dark green theme.
- Added a message for when every activity is within acceptable levels.
- The model file is loaded relative to `app.py`, so the app starts from any directory.
- Updated the requirements so they install on current Python versions (3.10–3.14).
- The notebook now reads the CSVs from `Datasets/` rather than a local Windows path.
- Removed two empty placeholder files.

## Author

**Khushal Narsaria** · [GitHub](https://github.com/Khushal-Narsaria) · [Portfolio](https://khushal-narsaria.github.io/)
