"""
Wildfire Risk Prediction Model - Training Script hey
--------------------------------------------------
Inputs : temperature (°C), humidity (%), wind_speed (km/h), rainfall (mm, last 24h)
Output : risk category -> Low Risk / Medium Risk / High Risk

Since no real dataset was provided, this script generates a large synthetic
dataset using well-established fire-weather domain rules (inspired by indices
like the Canadian FWI and the Fosberg Fire Weather Index), adds realistic
noise, and trains a RandomForestClassifier on it. The trained pipeline
(scaler + model + label encoder) is exported as a single .pkl file so it can
be reused for real-time predictions.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import joblib

RANDOM_STATE = 42
np.random.seed(RANDOM_STATE)

# --------------------------------------------------------------------------
# 1. Generate synthetic but realistic weather data
# --------------------------------------------------------------------------
N_SAMPLES = 15000

temperature = np.random.uniform(-5, 48, N_SAMPLES)        # °C
humidity    = np.random.uniform(2, 100, N_SAMPLES)        # %
wind_speed  = np.random.uniform(0, 80, N_SAMPLES)         # km/h
rainfall    = np.random.exponential(scale=4, size=N_SAMPLES)  # mm (mostly low, occasional heavy rain)
rainfall    = np.clip(rainfall, 0, 100)

df = pd.DataFrame({
    "temperature": temperature,
    "humidity": humidity,
    "wind_speed": wind_speed,
    "rainfall": rainfall
})

# --------------------------------------------------------------------------
# 2. Domain-based fire risk score (higher = more dangerous)
#    - Hot, dry, windy, no rain  -> High risk
#    - Rain or high humidity strongly suppress risk
# --------------------------------------------------------------------------
def compute_fire_risk_score(row):
    t, h, w, r = row["temperature"], row["humidity"], row["wind_speed"], row["rainfall"]

    temp_factor = np.clip((t - 10) / 35, 0, 1)          # rises above 10C, maxes ~45C
    humidity_factor = np.clip((100 - h) / 100, 0, 1)     # drier -> higher
    wind_factor = np.clip(w / 60, 0, 1)                  # more wind -> higher
    rain_suppression = np.exp(-r / 6)                    # rain quickly suppresses risk

    score = (0.35 * temp_factor +
             0.35 * humidity_factor +
             0.30 * wind_factor) * rain_suppression

    # small random noise to mimic real-world unpredictability
    score += np.random.normal(0, 0.03)
    return np.clip(score, 0, 1)

df["risk_score"] = df.apply(compute_fire_risk_score, axis=1)

# --------------------------------------------------------------------------
# 3. Convert continuous score into 3 classes
# --------------------------------------------------------------------------
def score_to_label(score):
    if score < 0.35:
        return "Low Risk"
    elif score < 0.65:
        return "Medium Risk"
    else:
        return "High Risk"

df["risk_level"] = df["risk_score"].apply(score_to_label)
df.drop(columns=["risk_score"], inplace=True)

print("Class distribution:\n", df["risk_level"].value_counts(), "\n")

# --------------------------------------------------------------------------
# 4. Train / test split
# --------------------------------------------------------------------------
X = df[["temperature", "humidity", "wind_speed", "rainfall"]]
y = df["risk_level"]

label_encoder = LabelEncoder()
y_encoded = label_encoder.fit_transform(y)   # High=0, Low=1, Medium=2 (alphabetical) - we store classes_ to map back

X_train, X_test, y_train, y_test = train_test_split(
    X, y_encoded, test_size=0.2, random_state=RANDOM_STATE, stratify=y_encoded
)

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# --------------------------------------------------------------------------
# 5. Train model
# --------------------------------------------------------------------------
model = RandomForestClassifier(
    n_estimators=300,
    max_depth=12,
    min_samples_leaf=3,
    random_state=RANDOM_STATE,
    n_jobs=-1
)
model.fit(X_train_scaled, y_train)

# --------------------------------------------------------------------------
# 6. Evaluate
# --------------------------------------------------------------------------
y_pred = model.predict(X_test_scaled)
acc = accuracy_score(y_test, y_pred)
print(f"Test Accuracy: {acc:.4f}\n")
print("Classification Report:\n",
      classification_report(y_test, y_pred, target_names=label_encoder.classes_))
print("Confusion Matrix:\n", confusion_matrix(y_test, y_pred))

feat_importance = pd.Series(model.feature_importances_, index=X.columns).sort_values(ascending=False)
print("\nFeature Importances:\n", feat_importance)

# --------------------------------------------------------------------------
# 7. Bundle everything needed for inference into ONE pkl file
# --------------------------------------------------------------------------
bundle = {
    "model": model,
    "scaler": scaler,
    "label_encoder": label_encoder,
    "feature_names": list(X.columns)
}

joblib.dump(bundle, "/home/claude/wildfire_risk_model.pkl")
print("\nSaved model bundle to wildfire_risk_model.pkl")
