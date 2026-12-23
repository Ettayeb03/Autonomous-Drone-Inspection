
import csv
import cv2
import json
import math
import os
import queue
import inspection_store as archive
import struct
import threading
import time
import torch
import numpy as np

from pathlib import Path
from datetime import datetime
from collections import Counter
from ultralytics import YOLO


# ==================================================
# 1. CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parent

MODEL_PATH = ROOT / "models" / "buildings.pt"

FRAME_PATH = (
    Path.home()
    / "DroneInspectionData"
    / "latest.frame"
)

SESSION = datetime.now().strftime(
    "%Y%m%d_%H%M%S_%f"
)

RESULTS = (
    ROOT
    / "resultats_camera"
    / "inspection"
    / SESSION
)

RAW_DIR = RESULTS / "originales"
ANNOTATED_DIR = RESULTS / "annotees"

CSV_PATH = RESULTS / "detections.csv"

DEVICE = 0 if torch.cuda.is_available() else "cpu"

CONFIDENCE = 0.25
IOU_THRESHOLD = 0.45
IMAGE_SIZE = 640

GAS_PATH = ROOT / "models" / "fuites.pt"
AUTO_SAVE = True

STREAM_TIMEOUT = 5.0

DISPLAY_WIDTH = 960
DISPLAY_HEIGHT = 600
PANEL_WIDTH = 310

WINDOW_NAME = "Drone Inspection AI"

CLASSES = {
    0: "crack",
    1: "leakage",
    2: "abscission",
    3: "corrosion",
    4: "bulge"
}

COLORS = {
    0: (60, 60, 245),
    1: (30, 165, 255),
    2: (40, 220, 240),
    3: (255, 180, 50),
    4: (220, 80, 200),
    5: (0, 205, 255)
}


# ==================================================
# 2. ETAT PARTAGE
# ==================================================

stop_event = threading.Event()

state_lock = threading.Lock()

frame_condition = threading.Condition(state_lock)

save_queue = queue.Queue(maxsize=100)

state = {
    "frame": None,
    "metadata": None,
    "frame_id": 0,
    "result": None,
    "camera_fps": 0.0,
    "ai_fps": 0.0,
    "inference_ms": 0.0,
    "last_frame_time": 0.0,
    "saved": 0,
    "dropped_saves": 0,
    "error": None
}


# ==================================================
# 3. INITIALISATION DES RESULTATS
# ==================================================

def initialize_results():

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    ANNOTATED_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    with CSV_PATH.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "capture_id",
            "timestamp",
            "simulation_time",
            "drone_x",
            "drone_y",
            "drone_z",
            "drone_yaw",
            "class_id",
            "class_name",
            "confidence",
            "x1",
            "y1",
            "x2",
            "y2",
            "original_image",
            "annotated_image",
            "capture_type"
        ])


# ==================================================
# 4. LECTURE DU FLUX WEBOTS
# ==================================================

FRAME_SLOTS = [FRAME_PATH, *(FRAME_PATH.with_name(f"camera_{i}.frame") for i in (1,2))]


def newest_slot():
    candidates = []
    for slot in FRAME_SLOTS:
        try:
            candidates.append((slot.stat().st_mtime_ns,slot))
        except OSError:
            continue
    if not candidates:
        raise FileNotFoundError(FRAME_PATH)
    return max(candidates)[1]


def read_frame(previous_signature):

    try:

        with newest_slot().open("rb") as file:

            info = os.fstat(file.fileno())

            signature = (
                info.st_mtime_ns,
                info.st_size
            )

            if signature == previous_signature:
                return None

            header = file.read(4)

            if len(header) != 4:
                return None

            metadata_size = struct.unpack(
                "<I",
                header
            )[0]

            if not 0 < metadata_size <= 65536:
                return None

            metadata_bytes = file.read(
                metadata_size
            )

            metadata = json.loads(
                metadata_bytes.decode("utf-8")
            )

            width = int(metadata["width"])
            height = int(metadata["height"])

            if not (
                0 < width <= 4096
                and 0 < height <= 4096
            ):
                return None

            raw = file.read()

        expected_size = width * height * 4

        if len(raw) != expected_size:
            return None

        image = np.frombuffer(
            raw,
            dtype=np.uint8
        ).reshape(
            height,
            width,
            4
        )

        image = cv2.cvtColor(
            image,
            cv2.COLOR_BGRA2BGR
        )

        return image, metadata, signature

    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        struct.error
    ):

        return None


# ==================================================
# 5. THREAD ACQUISITION CAMERA
# ==================================================

def camera_worker():

    signature = None

    frame_count = 0

    fps_start = time.perf_counter()

    while not stop_event.is_set():

        result = read_frame(signature)

        if result is None:

            stop_event.wait(0.005)
            continue

        image, metadata, signature = result

        now = time.perf_counter()

        frame_count += 1

        with frame_condition:

            state["frame"] = image
            state["metadata"] = metadata

            state["frame_id"] += 1

            state["last_frame_time"] = now

            elapsed = now - fps_start

            if elapsed >= 1.0:

                state["camera_fps"] = (
                    frame_count / elapsed
                )

                frame_count = 0
                fps_start = now

            frame_condition.notify_all()


# ==================================================
# 6. DETECTION YOLO
# ==================================================

def draw_detection(image, detection):
    x1, y1, x2, y2 = detection['bbox']
    color = COLORS[detection['display_id']]
    label = f"{detection['class_name']} {detection['confidence']:.2f}"
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), baseline = cv2.getTextSize(label, font, .45, 1)
    y = max(th + 5, y1)
    cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
    cv2.rectangle(image, (x1, y-th-5), (x1+tw+5, y+baseline), color, -1)
    cv2.putText(image, label, (x1+2, y-3), font, .45, (255,255,255), 1, cv2.LINE_AA)


def detect(model, image, use_half):

    start = time.perf_counter()

    structural, gas = model
    options = dict(source=image, conf=CONFIDENCE, iou=IOU_THRESHOLD,
                   imgsz=IMAGE_SIZE, device=DEVICE, quantize=16 if use_half else None, verbose=False)
    predictions = [(structural.predict(**options)[0], False),
                   (gas.predict(classes=[0], **options)[0], True)]
    # Transfer all boxes once per model instead of synchronizing per scalar.
    boxes = [(row, source) for pred,source in predictions if pred.boxes is not None
             for row in pred.boxes.cpu().data.tolist()]
    inference_ms = (time.perf_counter() - start) * 1000
    annotated = image.copy()
    detections = []
    for row, is_gas in boxes:
        class_id = int(row[-1])
        display_id = 5 if is_gas else class_id
        confidence = row[-2]
        x1,y1,x2,y2 = map(int,row[:4])
        class_name = "gas_leakage" if display_id == 5 else structural.names[class_id]

        detections.append({
            "display_id": display_id,
            "class_id": class_id,
            "class_name": class_name,
            "confidence": confidence,
            "bbox": (x1, y1, x2, y2)
        })

        draw_detection(annotated, detections[-1])

    return (
        annotated,
        detections,
        inference_ms
    )


# ==================================================
# 7. AJOUT D'UNE CAPTURE A LA FILE
# ==================================================

def enqueue_capture(result, capture_type):

    if result is None:
        return False

    if capture_type == "automatic":
        annotated = result["original"].copy()
        for detection in result["detections"]:
            draw_detection(annotated, detection)
    else:
        annotated = result["annotated"].copy()

    job = {
        "original": result["original"].copy(),
        "annotated": annotated,
        "metadata": result["metadata"].copy(),
        "detections": result["detections"].copy(),
        "capture_type": capture_type,
        "timestamp": datetime.now()
    }

    try:

        save_queue.put_nowait(job)

        return True

    except queue.Full:

        with state_lock:

            state["dropped_saves"] += 1

        print("[WARNING] File de captures pleine")

        return False


# ==================================================
# 8. THREAD INFERENCE
# ==================================================

def inference_worker():

    try:

        model = YOLO(str(MODEL_PATH)), YOLO(str(GAS_PATH))
        if model[0].names != CLASSES or model[1].names.get(0) != "gas_leakage":
            raise ValueError(f"Classes inattendues : {model[0].names}, {model[1].names}")

        use_half = DEVICE != "cpu"

        print(f"[DEVICE] {DEVICE}")
        print(f"[FP16] {use_half}")

        last_frame_id = 0

        processed = 0

        fps_start = time.perf_counter()

        while not stop_event.is_set():

            with frame_condition:

                frame_condition.wait_for(
                    lambda: (
                        state["frame_id"]
                        != last_frame_id
                        or stop_event.is_set()
                    ),
                    timeout=0.2
                )

                if stop_event.is_set():
                    break

                if (
                    state["frame"] is None
                    or state["frame_id"]
                    == last_frame_id
                ):
                    continue

                image = state["frame"]

                metadata = state["metadata"].copy()

                last_frame_id = state["frame_id"]

                received_at = state["last_frame_time"]

            try:

                annotated, detections, duration = (
                    detect(
                        model,
                        image,
                        use_half
                    )
                )

            except RuntimeError:

                if not use_half:
                    raise

                print("[FP16] Repli vers FP32")

                use_half = False

                model = YOLO(str(MODEL_PATH)), YOLO(str(GAS_PATH))

                annotated, detections, duration = (
                    detect(
                        model,
                        image,
                        False
                    )
                )

            result = {
                "original": image,
                "annotated": annotated,
                "metadata": metadata,
                "detections": detections,
                "received_at": received_at,
                "frame_id": last_frame_id
            }

            now = time.perf_counter()

            processed += 1

            with state_lock:

                state["result"] = result

                state["inference_ms"] = duration

                elapsed = now - fps_start

                if elapsed >= 1.0:

                    state["ai_fps"] = (
                        processed / elapsed
                    )

                    processed = 0

                    fps_start = now

    except Exception as error:

        with state_lock:

            state["error"] = str(error)

        print(f"[IA ERROR] {error}")

        stop_event.set()


# ==================================================
# 9. ENREGISTREMENT DES CAPTURES
# ==================================================

def save_capture(job):

    timestamp = job["timestamp"]

    capture_id = timestamp.strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    metadata = job["metadata"]

    detections = job["detections"]

    class_names = sorted({
        detection["class_name"]
        for detection in detections
    })

    suffix = (
        "_".join(class_names)
        if class_names
        else "manual"
    )

    filename = (
        f"{capture_id}_{suffix}.jpg"
    )

    raw_path = RAW_DIR / filename

    annotated_path = ANNOTATED_DIR / filename

    raw_ok = cv2.imwrite(
        str(raw_path),
        job["original"],
        [cv2.IMWRITE_JPEG_QUALITY, 95]
    )

    annotated_ok = cv2.imwrite(
        str(annotated_path),
        job["annotated"],
        [cv2.IMWRITE_JPEG_QUALITY, 95]
    )

    if not raw_ok or not annotated_ok:

        raw_path.unlink(missing_ok=True)
        annotated_path.unlink(missing_ok=True)

        raise OSError(
            "Echec de sauvegarde des images"
        )

    if job["capture_type"] == "automatic":
        archive.save(job, raw_path.read_bytes(), annotated_path.read_bytes())

    with CSV_PATH.open(
        "a",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        rows = detections or [None]

        for detection in rows:

            if detection is not None:

                details = [
                    detection["class_id"],
                    detection["class_name"],
                    round(
                        detection["confidence"],
                        4
                    ),
                    *detection["bbox"]
                ]

            else:

                details = [""] * 7

            writer.writerow([
                capture_id,
                timestamp.isoformat(),
                metadata.get("t"),
                metadata.get("x"),
                metadata.get("y"),
                metadata.get("z"),
                metadata.get("yaw"),
                *details,
                raw_path.relative_to(
                    RESULTS
                ).as_posix(),
                annotated_path.relative_to(
                    RESULTS
                ).as_posix(),
                job["capture_type"]
            ])

    with state_lock:

        state["saved"] += 1

    print(
        f"[CAPTURE] {filename} | "
        f"{len(detections)} detection(s)"
    )


# ==================================================
# 10. THREAD SAUVEGARDE
# ==================================================

def save_worker():

    while True:

        job = save_queue.get()

        try:

            if job is None:
                return

            save_capture(job)

        except Exception as error:

            print(f"[SAVE ERROR] {error}")

        finally:

            save_queue.task_done()


# ==================================================
# 11. REDIMENSIONNEMENT SANS DEFORMATION
# ==================================================

def fit_image(image, width, height):

    ih, iw = image.shape[:2]

    scale = min(
        width / iw,
        height / ih
    )

    nw = max(1, int(iw * scale))
    nh = max(1, int(ih * scale))

    resized = cv2.resize(
        image,
        (nw, nh),
        interpolation=cv2.INTER_LINEAR
    )

    canvas = np.zeros(
        (height, width, 3),
        dtype=np.uint8
    )

    x = (width - nw) // 2
    y = (height - nh) // 2

    canvas[
        y:y + nh,
        x:x + nw
    ] = resized

    return canvas


# ==================================================
# 12. OUTILS GRAPHIQUES
# ==================================================

def put_text(
    image,
    text,
    position,
    color=(230, 230, 230),
    scale=0.55,
    thickness=1
):

    cv2.putText(
        image,
        str(text),
        position,
        cv2.FONT_HERSHEY_SIMPLEX,
        scale,
        color,
        thickness,
        cv2.LINE_AA
    )


def format_value(value):

    try:

        number = float(value)

        if math.isfinite(number):

            return f"{number:.2f}"

    except (ValueError, TypeError):

        pass

    return "--"


# ==================================================
# 13. PANNEAU DES STATISTIQUES
# ==================================================

def create_panel(snapshot, detections):

    panel = np.full(
        (DISPLAY_HEIGHT, PANEL_WIDTH, 3),
        (27, 24, 22),
        dtype=np.uint8
    )

    counts = Counter(
        detection["display_id"]
        for detection in detections
    )

    put_text(
        panel,
        "DETECTIONS",
        (20, 35),
        (255, 255, 255),
        0.75,
        2
    )

    for index, name in (*CLASSES.items(), (5, "gas_leakage")):

        y = 70 + index * 50

        color = COLORS[index]

        cv2.rectangle(
            panel,
            (20, y - 13),
            (34, y + 1),
            color,
            -1
        )

        put_text(
            panel,
            name.upper(),
            (45, y),
            color
        )

        put_text(
            panel,
            f"Objets : {counts[index]}",
            (45, y + 23)
        )

    cv2.line(
        panel,
        (20, 365),
        (290, 365),
        (80, 80, 80),
        1
    )

    put_text(
        panel,
        f"Total visible : {len(detections)}",
        (20, 397),
        (0, 180, 255)
        if detections
        else (0, 220, 0),
        0.65
    )

    put_text(
        panel,
        f"Captures : {snapshot['saved']}",
        (20, 435),
        (255, 255, 255),
        0.7,
        2
    )

    put_text(
        panel,
        f"En attente : {save_queue.qsize()}",
        (20, 465)
    )

    put_text(
        panel,
        f"Ignorees : {snapshot['dropped_saves']}",
        (20, 490)
    )

    put_text(
        panel,
        "AUTO : 3 s"
        if AUTO_SAVE
        else "AUTO SAVE : OFF",
        (20, 525),
        (50, 220, 100)
        if AUTO_SAVE
        else (0, 180, 255)
    )

    put_text(
        panel,
        "S : Capture manuelle",
        (20, 560)
    )

    put_text(
        panel,
        "Q : Quitter",
        (20, 585)
    )

    return panel


# ==================================================
# 14. INTERFACE UNIQUE
# ==================================================

def create_dashboard(snapshot):

    result = snapshot["result"]

    now = time.perf_counter()

    connected = (
        snapshot["last_frame_time"] > 0
        and now - snapshot["last_frame_time"]
        < STREAM_TIMEOUT
    )

    if result is None:

        video = np.zeros(
            (DISPLAY_HEIGHT, DISPLAY_WIDTH, 3),
            dtype=np.uint8
        )

        put_text(
            video,
            "En attente du flux Webots...",
            (180, DISPLAY_HEIGHT // 2),
            scale=0.8
        )

        metadata = {}

        detections = []

        age = 0.0

    else:

        video = fit_image(
            result["annotated"],
            DISPLAY_WIDTH,
            DISPLAY_HEIGHT
        )

        metadata = result["metadata"]

        detections = result["detections"]

        age = now - result["received_at"]

    panel = create_panel(
        snapshot,
        detections
    )

    body = np.hstack(
        (video, panel)
    )

    total_width = (
        DISPLAY_WIDTH + PANEL_WIDTH
    )

    header = np.full(
        (105, total_width, 3),
        (35, 30, 27),
        dtype=np.uint8
    )

    put_text(
        header,
        "DRONE INSPECTION AI",
        (20, 30),
        (255, 255, 255),
        0.85,
        2
    )

    put_text(
        header,
        "Classes : " + (", ".join(sorted({d["class_name"] for d in detections})) or "aucune"),
        (20, 56),
        (255, 190, 80), 0.40
    )

    put_text(
        header,
        (
            f"GPS X={format_value(metadata.get('x'))}"
            f" | Y={format_value(metadata.get('y'))}"
            f" | Z={format_value(metadata.get('z'))} m"
        ),
        (20, 85)
    )

    put_text(
        header,
        f"CAM FPS : {snapshot['camera_fps']:.1f}",
        (550, 30)
    )

    put_text(
        header,
        f"IA FPS : {snapshot['ai_fps']:.1f}",
        (550, 56)
    )

    put_text(
        header,
        f"Inference : {snapshot['inference_ms']:.1f} ms",
        (550, 85)
    )

    put_text(
        header,
        "CUDA" if DEVICE != "cpu" else "CPU",
        (1040, 30),
        (50, 220, 100)
    )

    put_text(
        header,
        "LIVE" if connected else "OFFLINE",
        (1040, 56),
        (50, 220, 100)
        if connected
        else (0, 0, 255),
        0.65,
        2
    )

    put_text(
        header,
        f"Age IA : {age:.2f}s",
        (1040, 85)
    )

    return np.vstack(
        (header, body)
    )


# ==================================================
# 15. PROGRAMME PRINCIPAL
# ==================================================

def main():

    print("=" * 60)
    print(" DRONE INSPECTION AI")
    print("=" * 60)

    if not MODEL_PATH.is_file():

        raise FileNotFoundError(
            MODEL_PATH
        )

    if not GAS_PATH.exists():
        raise FileNotFoundError(GAS_PATH)
    archive.initialize()
    tracker = archive.ScreenTracker()
    print(f"[ARCHIVE] {len(tracker.seen)} observations en memoire")
    initialize_results()

    print("Classes disponibles :", ", ".join([*CLASSES.values(), "gas_leakage"]))
    print(f"[STREAM] {FRAME_PATH}")
    print(f"[RESULTS] {RESULTS}")
    print(f"[AUTO SAVE] {AUTO_SAVE}")

    camera_thread = threading.Thread(
        target=camera_worker,
        name="Camera"
    )

    ai_thread = threading.Thread(
        target=inference_worker,
        name="YOLO"
    )

    writer_thread = threading.Thread(
        target=save_worker,
        name="CaptureWriter"
    )

    writer_thread.start()
    camera_thread.start()
    ai_thread.start()

    cv2.namedWindow(
        WINDOW_NAME,
        cv2.WINDOW_NORMAL
    )

    cv2.resizeWindow(
        WINDOW_NAME,
        DISPLAY_WIDTH + PANEL_WIDTH,
        DISPLAY_HEIGHT + 105
    )

    last_render = 0.0

    displayed_result = None

    try:

        while not stop_event.is_set():

            now = time.perf_counter()

            if now - last_render >= 1 / 30:

                with state_lock:

                    snapshot = state.copy()

                dashboard = create_dashboard(
                    snapshot
                )

                cv2.imshow(
                    WINDOW_NAME,
                    dashboard
                )

                displayed_result = snapshot["result"]

                if AUTO_SAVE:
                    tracker.update(displayed_result, time.perf_counter(), enqueue_capture)
                last_render = now

            key = cv2.waitKey(5) & 0xFF

            if key in (ord("q"), 27):

                break

            if key == ord("s"):

                if enqueue_capture(
                    displayed_result,
                    "manual"
                ):

                    print("[MANUAL] Capture demandee")

            if cv2.getWindowProperty(
                WINDOW_NAME,
                cv2.WND_PROP_VISIBLE
            ) < 1:

                break

    except KeyboardInterrupt:

        pass

    finally:

        stop_event.set()

        with frame_condition:

            frame_condition.notify_all()

        camera_thread.join()

        ai_thread.join()

        # Terminer les sauvegardes restantes
        save_queue.put(None)

        save_queue.join()

        writer_thread.join()

        cv2.destroyAllWindows()

        print("\n" + "=" * 60)
        print(" BILAN DE LA MISSION")
        print("=" * 60)

        print(
            f"Captures sauvegardees : "
            f"{state['saved']}"
        )

        print(
            f"Captures ignorees : "
            f"{state['dropped_saves']}"
        )

        print(f"Resultats : {RESULTS}")

        if state["error"]:

            print(
                f"Erreur IA : {state['error']}"
            )


if __name__ == "__main__":
    main()
