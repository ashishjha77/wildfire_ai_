"""
Wildfire Risk Prediction - Inference Script hello
--------------------------------------------
Loads wildfire_risk_model.pkl and predicts risk level for new weather data.

Usage (as a script):
    python predict_wildfire_risk.py

Usage (as a module):
    from predict_wildfire_risk import predict_risk
    result = predict_risk(temperature=38, humidity=15, wind_speed=35, rainfall=0)
"""

import joblib
import pandas as pd

MODEL_PATH = "models/wildfire_risk_model.pkl"

# Load once at import time
_bundle = joblib.load(MODEL_PATH)
_model = _bundle["model"]
_scaler = _bundle["scaler"]
_label_encoder = _bundle["label_encoder"]
_feature_names = _bundle["feature_names"]


def predict_risk(temperature: float, humidity: float, wind_speed: float, rainfall: float) -> dict:
    """
    Predict wildfire risk level from weather inputs.

    Parameters
    ----------
    temperature : float   -> degrees Celsius
    humidity    : float   -> percentage (0-100)
    wind_speed  : float   -> km/h
    rainfall    : float   -> mm in the last 24 hours

    Returns
    -------
    dict with keys: 'risk_level', 'confidence', 'probabilities'
    """
    X = pd.DataFrame([{
        "temperature": temperature,
        "humidity": humidity,
        "wind_speed": wind_speed,
        "rainfall": rainfall
    }])[_feature_names]

    X_scaled = _scaler.transform(X)

    pred_encoded = _model.predict(X_scaled)[0]
    pred_label = _label_encoder.inverse_transform([pred_encoded])[0]

    probs = _model.predict_proba(X_scaled)[0]
    prob_dict = {cls: round(float(p), 4) for cls, p in zip(_label_encoder.classes_, probs)}

    return {
        "risk_level": pred_label,
        "confidence": round(float(max(probs)), 4),
        "probabilities": prob_dict
    }


if __name__ == "__main__":
    test_cases = [
        {"temperature": 42, "humidity": 12, "wind_speed": 40, "rainfall": 0},   # expect High
        {"temperature": 25, "humidity": 55, "wind_speed": 15, "rainfall": 2},   # expect Medium/Low
        {"temperature": 18, "humidity": 85, "wind_speed": 5,  "rainfall": 20},  # expect Low
        {"temperature": 36, "humidity": 20, "wind_speed": 30, "rainfall": 0.5},
    ]

    print(f"{'Temp(C)':>8} {'Hum(%)':>8} {'Wind(km/h)':>11} {'Rain(mm)':>9}  ->  Risk (confidence)")
    print("-" * 70)
    for case in test_cases:
        result = predict_risk(**case)
        print(f"{case['temperature']:>8} {case['humidity']:>8} {case['wind_speed']:>11} "
              f"{case['rainfall']:>9}  ->  {result['risk_level']} ({result['confidence']*100:.1f}%)  "
              f"| probs={result['probabilities']}")
