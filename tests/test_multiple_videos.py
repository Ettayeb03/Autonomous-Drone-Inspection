
from ultralytics import YOLO
from pathlib import Path
import torch
import csv

# ==========================================
# CONFIGURATION
# ==========================================

MODEL_PATH = "models/buildings.pt"
VIDEO_DIR = Path("videos_test")
OUTPUT_DIR = Path("runs/video_tests")

IMG_SIZE = 768
CONFIDENCE = 0.15
DEVICE = 0 if torch.cuda.is_available() else "cpu"

VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv"}

# ==========================================
# CHARGEMENT DU MODELE
# ==========================================

print("[INFO] Chargement du modèle...")
model = YOLO(MODEL_PATH)

print("[INFO] Classes :", model.names)
print("[INFO] Device :", DEVICE)

# ==========================================
# RECHERCHE DES VIDEOS
# ==========================================

videos = sorted(
    video for video in VIDEO_DIR.iterdir()
    if video.is_file() and video.suffix.lower() in VIDEO_EXTENSIONS
)

if not videos:
    raise FileNotFoundError(
        f"Aucune vidéo trouvée dans {VIDEO_DIR}"
    )

print(f"[INFO] {len(videos)} vidéos trouvées.")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ==========================================
# ANALYSE
# ==========================================

summary = []

for index, video in enumerate(videos, start=1):

    print(f"\n[{index}/{len(videos)}] Analyse : {video.name}")

    # La classe attendue est extraite du nom du fichier
    filename = video.stem.lower()

    expected_class = next(
        (name for name in model.names.values()
         if name.lower() in filename),
        "unknown"
    )

    detection_counts = {
        name: 0 for name in model.names.values()
    }

    frames_with_class = {
        name: 0 for name in model.names.values()
    }

    total_frames = 0
    frames_with_detection = 0

    results = model.predict(
        source=str(video),
        imgsz=IMG_SIZE,
        conf=CONFIDENCE,
        device=DEVICE,
        save=True,
        show=False,
        stream=True,
        project=str(OUTPUT_DIR),
        name=video.stem,
        exist_ok=True,
        verbose=False
    )

    for result in results:

        total_frames += 1

        if result.boxes is None or len(result.boxes) == 0:
            continue

        frames_with_detection += 1
        classes_in_frame = set()

        for cls in result.boxes.cls.cpu().numpy():

            class_name = model.names[int(cls)]

            detection_counts[class_name] += 1
            classes_in_frame.add(class_name)

        for class_name in classes_in_frame:
            frames_with_class[class_name] += 1

    print(f"Frames analysées : {total_frames}")
    print(f"Frames avec détection : {frames_with_detection}")

    for class_name in detection_counts:
        print(
            f"{class_name}: {detection_counts[class_name]} "
            f"détections sur {frames_with_class[class_name]} frames"
        )

    summary.append({
        "video": video.name,
        "classe_attendue": expected_class,
        "frames_analysees": total_frames,
        "frames_avec_detection": frames_with_detection,
        "crack": detection_counts.get("crack", 0),
        "abscission": detection_counts.get("abscission", 0),
        "corrosion": detection_counts.get("corrosion", 0)
    })

# ==========================================
# EXPORT CSV
# ==========================================

csv_path = OUTPUT_DIR / "rapport_global.csv"

with open(csv_path, "w", newline="", encoding="utf-8-sig") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=summary[0].keys()
    )

    writer.writeheader()
    writer.writerows(summary)

print("\n==========================================")
print("[OK] Toutes les vidéos ont été analysées.")
print(f"[CSV] {csv_path}")
print(f"[VIDEOS ANNOTEES] {OUTPUT_DIR}")
print("==========================================")
