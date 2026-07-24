from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import numpy as np
import tensorflow as tf
from tensorflow.keras.utils import load_img, img_to_array
import io
from PIL import Image
import os


# If the file contains a dictionary, extract the actual model
if isinstance(risk_model, dict):
    if "model" in risk_model:
        risk_model = risk_model["model"]
    else:
        raise ValueError("Loaded dictionary does not contain a 'model' key")



# Silence unnecessary warning logs
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '2'

app = FastAPI(title="Wildfire Detection API")

# Allow requests from the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production, this should be restricted
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

MODEL_PATH = "models/wildfire_detection_model.keras"

print("Loading trained model for API...")
model = None
if os.path.exists(MODEL_PATH):
    model = tf.keras.models.load_model(MODEL_PATH)
else:
    print(f"Warning: Model not found at {MODEL_PATH}")

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    if model is None:
        return {"error": "Model not loaded on server."}
        
    try:
        # Read image
        contents = await file.read()
        image = Image.open(io.BytesIO(contents)).convert('RGB')
        
        # Resize and preprocess for the model
        image = image.resize((224, 224))
        img_array = np.array(image) / 255.0
        img_array = np.expand_dims(img_array, axis=0)
        
        # Run detection
        prediction = model.predict(img_array, verbose=0)[0][0]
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

if __name__ == "__main__":
    print("Starting server on port 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000)

class RiskInput(BaseModel):
    temperature: float
    humidity: float
    wind_speed: float
    rainfall: float
import joblib
import numpy as np
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

# Load the bundle
bundle = joblib.load("wildfire_risk_model.pkl")
model = bundle["model"]              # the trained RandomForestClassifier
scaler = bundle["scaler"]            # the StandardScaler
label_encoder = bundle["label_encoder"]  # maps numbers back to labels
feature_names = bundle["feature_names"]  # list of features


class RiskInput(BaseModel):
    temperature: float
    humidity: float
    wind_speed: float
    rainfall: float

@app.post("/predict-risk")
def predict_risk(data: RiskInput):
    input_data = [[
        float(data.temperature),
        float(data.humidity),
        float(data.wind_speed),
        float(data.rainfall)
    ]]

    # Scale input
    input_scaled = scaler.transform(input_data)

    # Predict class
    prediction_encoded = model.predict(input_scaled)[0]
    prediction_label = label_encoder.inverse_transform([prediction_encoded])[0]

    # Probabilities
    probabilities = model.predict_proba(input_scaled)[0]
    classes = label_encoder.classes_

    return {
        "success": True,
        "risk": prediction_label,
        "confidence": round(float(max(probabilities)) * 100, 2),
        "probabilities": {
            str(classes[i]): round(float(probabilities[i]) * 100, 2)
            for i in range(len(classes))
        }
    }








