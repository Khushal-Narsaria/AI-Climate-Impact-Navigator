# Legacy files (kept for history)

These come from the first version of the project and are no longer used by the app.

- `IBM FINAL ML MODEL.ipynb`: the original notebook. It loads the CSVs, label-encodes and scales them, and defines a hand-written dictionary of six recommendations, which it pickled as `recommendations_model.pkl`. **No predictive model is trained in it**: only a LabelEncoder and a StandardScaler are fitted. RandomForestRegressor and KMeans are imported but never trained, and one cell calls `kmeans.predict` on an object that is never created. The earlier "ML model" description was therefore inaccurate. Outputs have been cleared to keep the repo small. The pickle has been removed.
- `final_recommendations.csv`: fixed "expected reduction" numbers per activity. They did not depend on the user's inputs. The current calculator computes each saving from your own inputs instead.

The emission-factor CSV the notebook used is still at `Datasets/Activity-Based_Emissions.csv`, and its transport and waste values feed `data/emission_factors.json` (flagged there as unverified).
