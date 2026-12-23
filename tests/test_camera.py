import argparse
import time
from pathlib import Path

import cv2
import torch
from ultralytics import YOLO


def parse_args():
    parser = argparse.ArgumentParser(description='Detection YOLO en temps reel avec webcam')
    parser.add_argument('--model', default='models/buildings.pt', help='Chemin des poids .pt')
    parser.add_argument('--camera', type=int, default=0, help='Indice webcam (0 par defaut)')
    parser.add_argument('--imgsz', type=int, default=768, help='Taille image pour inference')
    parser.add_argument('--conf', type=float, default=0.346, help='Seuil de confiance')
    parser.add_argument('--iou', type=float, default=0.7, help='Seuil NMS')
    parser.add_argument('--width', type=int, default=1280)
    parser.add_argument('--height', type=int, default=720)
    parser.add_argument('--save', action='store_true', help='Enregistrer la video annotee')
    parser.add_argument('--output', default='resultats_camera.mp4')
    return parser.parse_args()


def main():
    args = parse_args()
    if not (0 <= args.conf <= 1 and 0 <= args.iou <= 1):
        raise SystemExit('--conf et --iou doivent etre compris entre 0 et 1')
    if args.imgsz <= 0 or args.width <= 0 or args.height <= 0:
        raise SystemExit('Les dimensions doivent etre positives')

    model_path = Path(args.model).expanduser().resolve()
    if not model_path.is_file():
        raise SystemExit(f'Modele introuvable : {model_path}')

    device = 0 if torch.cuda.is_available() else 'cpu'
    print(f'[INFO] Chargement : {model_path}')
    model = YOLO(str(model_path))
    print('[INFO] Classes :', model.names)
    print('[INFO] Device :', torch.cuda.get_device_name(0) if device == 0 else 'CPU')

    cap = cv2.VideoCapture(args.camera, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap.release()
        cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError(f'Impossible d\'ouvrir la camera {args.camera}')

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

    writer = None
    last_time = time.perf_counter()
    print('[INFO] Appuyer sur Q pour quitter ; S pour enregistrer une capture.')

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print('[AVERTISSEMENT] Lecture camera impossible.')
                break

            result = model.predict(
                source=frame,
                imgsz=args.imgsz,
                conf=args.conf,
                iou=args.iou,
                device=device,
                verbose=False,
            )[0]
            annotated = result.plot()
            now = time.perf_counter()
            fps = 1.0 / max(now - last_time, 1e-6)
            last_time = now
            n = len(result.boxes) if result.boxes is not None else 0
            cv2.putText(annotated, f'FPS: {fps:.1f} | Detections: {n} | Conf: {args.conf:.3f}',
                        (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

            if args.save:
                if writer is None:
                    output_path = Path(args.output).expanduser().resolve()
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    h, w = annotated.shape[:2]
                    camera_fps = cap.get(cv2.CAP_PROP_FPS)
                    if not 1 <= camera_fps <= 120:
                        camera_fps = 20.0
                    writer = cv2.VideoWriter(str(output_path), cv2.VideoWriter_fourcc(*'mp4v'),
                                             camera_fps, (w, h))
                    if not writer.isOpened():
                        raise RuntimeError(f'Impossible de creer la video : {output_path}')
                    print(f'[INFO] Video : {output_path}')
                writer.write(annotated)

            cv2.imshow('DroneInspection - YOLO best4', annotated)
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            if key == ord('s'):
                filename = f'capture_{time.strftime("%Y%m%d_%H%M%S")}.jpg'
                if cv2.imwrite(filename, annotated):
                    print(f'[INFO] Capture : {filename}')
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        cv2.destroyAllWindows()
        print('[INFO] Camera fermee.')


if __name__ == '__main__':
    main()

