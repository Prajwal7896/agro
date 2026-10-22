
import json
from pathlib import Path

import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "saved_model" / "combined" / "combined_best.pth"
CLASSES_PATH = BASE_DIR / "saved_model" / "combined" / "combined_classes.json"

DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")

TRANSFORM = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])


def load_classes():
    with open(CLASSES_PATH, "r", encoding="utf-8") as file:
        classes = json.load(file)

    if isinstance(classes, dict):
        classes = list(classes.keys())

    if not isinstance(classes, list) or not classes:
        raise ValueError("Invalid class labels file.")

    return classes


CLASSES = load_classes()


def load_model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Model not found: {MODEL_PATH}")

    checkpoint = torch.load(
        MODEL_PATH,
        map_location=DEVICE,
        weights_only=True
    )

    if isinstance(checkpoint, nn.Module):
        model = checkpoint
    else:
        if isinstance(checkpoint, dict):
            state_dict = checkpoint.get(
                "model_state_dict",
                checkpoint.get("state_dict", checkpoint)
            )
        else:
            raise ValueError("Unsupported model checkpoint format.")

        state_dict = {
            key.removeprefix("module."): value
            for key, value in state_dict.items()
        }

        model = models.resnet18(weights=None)
        model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
        model.load_state_dict(state_dict)

    model.to(DEVICE)
    model.eval()
    return model


MODEL = load_model()


def predict_image(image):
    if isinstance(image, (str, Path)):
        image = Image.open(image)

    image = image.convert("RGB")
    tensor = TRANSFORM(image).unsqueeze(0).to(DEVICE)

    with torch.inference_mode():
        outputs = MODEL(tensor)
        probabilities = torch.softmax(outputs, dim=1)
        confidence, predicted_index = torch.max(probabilities, dim=1)

    index = predicted_index.item()
    label = CLASSES[index]

    if label.startswith("grapes_"):
        crop = "Grape"
        disease = label[len("grapes_"):]
    elif label.startswith("sugarcane_"):
        crop = "Sugarcane"
        disease = label[len("sugarcane_"):]
    else:
        crop = "Unknown"
        disease = label

    disease = disease.replace("Grape___", "")
    disease = disease.replace("Sugarcane___", "")
    disease = disease.replace("___", " ")
    disease = disease.replace("_", " ").strip()

    return {
        "crop": crop,
        "predicted_disease": disease,
        "class_name": label,
        "confidence": round(confidence.item() * 100, 2)
    }
