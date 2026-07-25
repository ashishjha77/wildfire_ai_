"""
api.py — Wildfire AI Combined API
--------------------------------------------------
Serves BOTH wildfire endpoints on one FastAPI app / one port:

    POST /predict       -> image-based fire detection (Keras CNN)
    POST /predict-risk  -> weather-based risk prediction (Low/Medium/High)
    GET  /              -> health check for both models

Run:
    pip install fastapi uvicorn tensorflow pillow numpy joblib pandas scikit-learn --break-system-packages
    uvicorn api:app --reload --port 8000

Expected files next to this script:
    models/wildfire_detection_model.keras   (image detection model)
    wildfire_risk_model.pkl                 (weather risk model bundle)
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import numpy as np
import tensorflow as tf
import io
from PIL import Image
import joblib
import pandas as pd
import os

# Silence unnecessary TensorFlow warning logs
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'

app = FastAPI(title="Wildfire AI API")

# Allow requests from the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict this to your frontend's origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------------------------------------------------
# 1. Load the image detection model (Detection tab)
# --------------------------------------------------------------------------
DETECTION_MODEL_PATH = "models/wildfire_detection_model.keras"

print("Loading wildfire detection model...")
detection_model = None
if os.path.exists(DETECTION_MODEL_PATH):
    detection_model = tf.keras.models.load_model(DETECTION_MODEL_PATH)
else:
    print(f"Warning: Detection model not found at {DETECTION_MODEL_PATH}")

# --------------------------------------------------------------------------
# 2. Load the weather-based risk model (Prediction tab)
# --------------------------------------------------------------------------
RISK_MODEL_PATH = "models/wildfire_risk_model.pkl"

print("Loading wildfire risk prediction model...")
risk_bundle = None
risk_load_error = None
if os.path.exists(RISK_MODEL_PATH):
    try:
        risk_bundle = joblib.load(RISK_MODEL_PATH)
    except Exception as e:
        risk_load_error = str(e)
        print(f"Warning: Failed to load risk model: {e}")
else:
    risk_load_error = f"File not found at {RISK_MODEL_PATH}"
    print(f"Warning: Risk model not found at {RISK_MODEL_PATH}")


# --------------------------------------------------------------------------
# Health check — reports status of both models
# --------------------------------------------------------------------------
@app.get("/")
def health_check():
    return {
        "status": "ok",
        "detection_model_loaded": detection_model is not None,
        "risk_model_loaded": risk_bundle is not None,
        "risk_model_error": risk_load_error,
    }


# --------------------------------------------------------------------------
# /predict — image-based fire detection (Detection tab)
# --------------------------------------------------------------------------
@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    if detection_model is None:
        return {"success": False, "error": "Detection model not loaded on server."}

    try:
        # Read image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert('RGB')

        # Resize and preprocess for the model
        image = image.resize((224, 224))
        img_array = np.array(image) / 255.0
        img_array = np.expand_dims(img_array, axis=0)

        # Run detection
        prediction = detection_model.predict(img_array, verbose=0)[0][0]
        prediction_value = float(prediction)

        is_fire = prediction_value >= 0.5
        confidence = prediction_value if is_fire else (1 - prediction_value)

        return {
            "success": True,
            "fire_detected": is_fire,
            "confidence": confidence,
            "raw_score": prediction_value
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


# --------------------------------------------------------------------------
# /predict-risk — weather-based risk prediction (Prediction tab)
# --------------------------------------------------------------------------
class WeatherInput(BaseModel):
    temperature: float = Field(..., description="Temperature in Celsius", example=35.0)
    humidity: float = Field(..., ge=0, le=100, description="Relative humidity in %", example=20.0)
    wind_speed: float = Field(..., ge=0, description="Wind speed in km/h", example=25.0)
    rainfall: float = Field(..., ge=0, description="Rainfall in the last 24h, in mm", example=0.0)


@app.post("/predict-risk")
def predict_risk(payload: WeatherInput):
    if risk_bundle is None:
        raise HTTPException(status_code=500, detail=f"Risk model not loaded: {risk_load_error}")

    try:
        model = risk_bundle["model"]
        scaler = risk_bundle["scaler"]
        label_encoder = risk_bundle["label_encoder"]
        feature_names = risk_bundle["feature_names"]

        X = pd.DataFrame([{
            "temperature": payload.temperature,
            "humidity": payload.humidity,
            "wind_speed": payload.wind_speed,
            "rainfall": payload.rainfall,
        }])[feature_names]

        X_scaled = scaler.transform(X)

        pred_encoded = model.predict(X_scaled)[0]
        pred_label = label_encoder.inverse_transform([pred_encoded])[0]

        probs = model.predict_proba(X_scaled)[0]
        prob_dict = {cls: round(float(p), 4) for cls, p in zip(label_encoder.classes_, probs)}

        return {
            "success": True,
            "risk_level": pred_label,
            "confidence": round(float(max(probs)), 4),
            "probabilities": prob_dict,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    import uvicorn
    print("Starting server on port 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000)







