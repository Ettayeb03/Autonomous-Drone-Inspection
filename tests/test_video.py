from pathlib import Path

from ultralytics import YOLO
import cv2
import torch
import time

# =====================================
# CONFIGURATION
# =====================================

ROOT = Path(__file__).resolve().parents[1]
MODEL_BUILDINGS = ROOT / "models" / "buildings.pt"
MODEL_FUITES = ROOT / "models" / "fuites.pt"

CAMERA_ID = 0

IMG_SIZE = 768
CONFIDENCE = 0.7
CLASS_ID = 0

DEVICE = 0 if torch.cuda.is_available() else "cpu"

# =====================================
# CHARGEMENT DES MODELES
# =====================================

for model_path in (MODEL_BUILDINGS, MODEL_FUITES):
    if not model_path.is_file():
        raise FileNotFoundError(f"[ERREUR] Modele introuvable : {model_path}")

print("[INFO] Chargement de buildings.pt...")
model_buildings = YOLO(str(MODEL_BUILDINGS))

print("[INFO] Chargement de fuites.pt...")
model_fuites = YOLO(str(MODEL_FUITES))

print("[INFO] Classes Buildings :", model_buildings.names)
print("[INFO] Classes Fuites :", model_fuites.names)
print(f"[INFO] Classe testee : {CLASS_ID}")
print("[INFO] Device :", DEVICE)

# =====================================
# INITIALISATION CAMERA
# =====================================

cap = cv2.VideoCapture(CAMERA_ID)

if not cap.isOpened():
    raise RuntimeError("[ERREUR] Impossible d'ouvrir la camera")

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

print("\n[INFO] Camera demarree")
print("[INFO] Appuie sur Q pour quitter")

# =====================================
# BOUCLE DE DETECTION
# =====================================

prev_time = time.time()

try:
    while True:

        ret, frame = cap.read()

        if not ret:
            print("[ERREUR] Impossible de lire la frame")
            break

        # ---------------------------------
        # DETECTION MODELE BUILDINGS
        # ---------------------------------

        results_buildings = model_buildings.predict(
            source=frame,
            imgsz=IMG_SIZE,
            conf=CONFIDENCE,
            classes=[CLASS_ID],
            device=DEVICE,
            verbose=False
        )

        # ---------------------------------
        # DETECTION MODELE FUITES
        # ---------------------------------

        results_fuites = model_fuites.predict(
            source=frame,
            imgsz=IMG_SIZE,
            conf=CONFIDENCE,
            classes=[CLASS_ID],
            device=DEVICE,
            verbose=False
        )

        # ---------------------------------
        # DESSIN DES DETECTIONS
        # ---------------------------------

        annotated = frame.copy()

        # Buildings : couleurs du modèle
        annotated = results_buildings[0].plot(
            img=annotated,
            line_width=2,
            labels=True,
            conf=True
        )

        # Fuites : dessin avec couleur personnalisée
        for box in results_fuites[0].boxes:

            x1, y1, x2, y2 = map(
                int, box.xyxy[0].tolist()
            )

            confidence = float(box.conf[0])
            class_id = int(box.cls[0])

            class_name = model_fuites.names[class_id]

            # Couleur cyan pour le modèle Fuites
            color = (255, 255, 0)

            cv2.rectangle(
                annotated,
                (x1, y1),
                (x2, y2),
                color,
                2
            )

            label = f"FUITES: {class_name} {confidence:.2f}"

            cv2.putText(
                annotated,
                label,
                (x1, max(y1 - 10, 20)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )

        # ---------------------------------
        # FPS
        # ---------------------------------

        current_time = time.time()
        fps = 1 / max(current_time - prev_time, 1e-6)
        prev_time = current_time

        cv2.putText(
            annotated,
            f"FPS: {fps:.1f}",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 0),
            2
        )

        cv2.putText(
            annotated,
            "BUILDINGS: Green/YOLO | FUITES: Cyan/YOLO",
            (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2
        )

        # ---------------------------------
        # AFFICHAGE
        # ---------------------------------

        cv2.imshow(
            "DroneInspection - Multi Model Detection",
            annotated
        )

        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

finally:
    cap.release()
    cv2.destroyAllWindows()

    print("\n[INFO] Camera arretee")
