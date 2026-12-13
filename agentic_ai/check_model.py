import os
import json
import numpy as np
from PIL import Image
import tensorflow as tf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
model = tf.keras.models.load_model(os.path.join(BASE_DIR, "models", "crop_disease_model.keras"))
with open(os.path.join(BASE_DIR, "models", "class_names.json"), "r", encoding="utf-8") as f:
    class_names = json.load(f)

print("1. Model Input Shape:", model.input_shape)
print("2. Model Output Classes Count:", model.output_shape[-1])
print("3. class_names.json Count:", len(class_names))
print("4. Is class_names strictly sorted alphabetically?:", class_names == sorted(class_names))
print("5. First 5 classes in JSON:", class_names[:5])

# Check if model already has a Rescaling layer built inside it
layer_types = [layer.__class__.__name__ for layer in model.layers]
print("6. Built-in Rescaling layer present?:", "Rescaling" in layer_types)

# Test both preprocessing methods on a sample image
TEST_IMAGE = r"C:\Users\TechnoX\OneDrive\Pictures\Screenshots\Screenshot 2026-12-13 175616.png"  # <-- Apni kisi image ka path dein

if os.path.exists(TEST_IMAGE):
    img = Image.open(TEST_IMAGE).convert("RGB").resize((224, 224))
    raw = np.array(img, dtype=np.float32)

    modes = {
        "Mode A [-1, 1] (MobileNetV2 default)": (raw / 127.5) - 1.0,
        "Mode B [0, 1]  (rescale=1./255)": raw / 255.0,
        "Mode C [0, 255] (Built-in Rescaling)": raw,
    }

    for name, arr in modes.items():
        preds = model.predict(np.expand_dims(arr, axis=0), verbose=0)[0]
        top3 = np.argsort(preds)[::-1][:3]
        print(f"\n--- {name} ---")
        for idx in top3:
            print(f"   {class_names[idx]}: {preds[idx]*100:.2f}%")