
from pathlib import Path
from ultralytics import YOLO
import torch
import cv2
import time

# ==========================================
# CONFIGURATION
# ==========================================

ROOT = Path(__file__).resolve().parents[1]

MODELS_DIR = ROOT / "models"
TEXTURES_DIR = ROOT / "worlds" / "textures"
RESULTS_DIR = ROOT / "resultats_camera" / "tests_modeles"

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

DEVICE = 0 if torch.cuda.is_available() else "cpu"

CONFIDENCE = 0.25
IMAGE_SIZE = 640

MODELS = {
    "buildings": MODELS_DIR / "buildings.pt",
    "fuites": MODELS_DIR / "fuites.pt"
}

IMAGES = [
    TEXTURES_DIR / "clean.jpg",
    TEXTURES_DIR / "crack.jpg",
    TEXTURES_DIR / "leak.jpg"
]

print("=" * 60)
print(" DRONE INSPECTION - TEST DES MODELES YOLO")
print("=" * 60)

print("PyTorch :", torch.__version__)
print("CUDA :", torch.cuda.is_available())
print("Device :", DEVICE)

if torch.cuda.is_available():
    print("GPU :", torch.cuda.get_device_name(0))

# ==========================================
# TEST DES MODELES
# ==========================================

for model_name, model_path in MODELS.items():

    print("\n" + "=" * 60)
    print(f"MODELE : {model_name}")
    print("=" * 60)

    if not model_path.exists():
        print(f"[ERROR] Modele introuvable : {model_path}")
        continue

    try:
        model = YOLO(str(model_path))

        print("[OK] Modele charge")

        print("\nClasses du modele :")

        for class_id, class_name in model.names.items():
            print(f"  {class_id} : {class_name}")

        # Test sur chaque texture
        for image_path in IMAGES:

            if not image_path.exists():
                print(f"[ERROR] Image absente : {image_path}")
                continue

            print(f"\n[TEST] {image_path.name}")

            start = time.perf_counter()

            results = model.predict(
                source=str(image_path),
                conf=CONFIDENCE,
                imgsz=IMAGE_SIZE,
                device=DEVICE,
                verbose=False
            )

            elapsed = time.perf_counter() - start

            result = results[0]

            boxes = result.boxes

            count = len(boxes) if boxes is not None else 0

            print(f"Detections : {count}")
            print(f"Temps total : {elapsed * 1000:.1f} ms")

            if count == 0:
                print("[INFO] Aucune anomalie detectee")

            else:
                for box in boxes:

                    class_id = int(box.cls.item())
                    confidence = float(box.conf.item())

                    class_name = model.names[class_id]

                    print(
                        f"  - {class_name} : "
                        f"{confidence * 100:.2f}%"
                    )

            # Sauvegarde du resultat annote
            annotated_image = result.plot()

            output_path = RESULTS_DIR / (
                f"{model_name}_{image_path.stem}.jpg"
            )

            if cv2.imwrite(str(output_path), annotated_image):
                print(f"[SAVED] {output_path.name}")
            else:
                print("[ERROR] Echec de sauvegarde")

        del model

        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    except Exception as error:
        print(f"[ERROR] {error}")
        raise

print("\n" + "=" * 60)
print(" TESTS TERMINES")
print(f" Resultats : {RESULTS_DIR}")
print("=" * 60)
