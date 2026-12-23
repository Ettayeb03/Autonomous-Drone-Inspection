# DroneInspection · Webots, YOLO et React

## Démarrer le projet sous Windows

Dans le dossier DroneInspection, exécuter dans PowerShell ou dans le terminal de VS Code :

```powershell
python main.py
```

Cette commande utilise automatiquement Python de `.venv`, ouvre le monde Webots en temps réel, démarre la galerie React sur http://127.0.0.1:8765 et lance les deux détecteurs dans la fenêtre Drone Inspection AI. Garder le terminal ouvert. Si ce monde est déjà ouvert, sa session est conservée. Cliquer sur Lecture dans Webots si elle était en pause.

Q ou Échap dans la fenêtre d’inspection termine l’analyse et ferme le serveur démarré par cette commande. Webots reste ouvert pour conserver le vol. Une galerie déjà active reste disponible.

Le drone explore les 36 zones en ordre aléatoire et marque un arrêt devant les quatre installations de gaz. Les textures représentent des fuites synthétiques. Les journaux GPS sont dans `%USERPROFILE%\DroneInspectionData`.

Chaque anomalie doit rester détectée pendant 3 secondes réelles dans le flux rendu par OpenCV. Chaque défaut confirmé reçoit une capture avec sa propre annotation. Pour comparer deux observations de même classe sur une façade, le suivi estime leur position horizontale et leur hauteur sur le mur à partir de la pose du drone et du champ de vision. La tolérance par axe vaut 35 % de la plus petite dimension correspondante, entre 10 et 55 cm. Les défauts trop proches ou mal localisés peuvent être confondus. Les quatre stations de gaz gardent chacune une seule fuite de gaz. La position des anciennes observations est recalculée en mémoire au démarrage si nécessaire. La galerie SQLite fournit la mémoire au démarrage, même après un nouveau vol. La caméra continue d’afficher les prédictions. La position GPS du drone, son cap et le centre de la boîte permettent d’estimer la surface observée. Hors carte, la comparaison de la position, du cap et du recouvrement reste approximative. La suppression d’une capture dans la galerie autorise une nouvelle capture après redémarrage si aucune autre observation du même défaut ne subsiste. La touche S exporte une capture manuelle sur disque uniquement. Q ferme le programme.

La base locale `captures.sqlite3` contient les JPEG originaux et annotés, l’heure, les détections confirmées et la pose du drone. Les annotations affichent toutes les prédictions de la scène. Les coordonnées sont celles du drone. Les exports CSV et JPEG restent disponibles dans `resultats_camera`. React est fourni localement avec les licences. Les deux poids sont à placer dans `models` après clonage. L’identifiant 0 désigne une fissure pour buildings.pt et une fuite de gaz pour fuites.pt.

## Overview

**Autonomous Drone Inspection** is an intelligent industrial inspection platform combining autonomous robotics, artificial intelligence, computer vision, and full-stack web development.

Developed as an engineering Capstone project at the Moroccan School of Engineering Sciences (EMSI), the system is designed to automate structural inspections of industrial facilities using an autonomous drone equipped with a deep learning-based defect detection system.

The platform combines a realistic 3D industrial environment, autonomous navigation, real-time image processing, anomaly detection, centralized data management, and interactive inspection dashboards.

Its primary objective is to improve inspection efficiency, reduce human exposure to hazardous environments, and support preventive industrial maintenance.

## Project Objectives

- Automate structural inspections using autonomous drones.
- Detect and classify structural defects in real time.
- Reduce human intervention in hazardous industrial environments.
- Improve inspection traceability and anomaly monitoring.
- Centralize inspection missions and detection results.
- Support preventive maintenance through intelligent reporting.
- Provide a scalable foundation for real-world industrial deployment.

## Key Features

### Autonomous Drone Navigation

- Autonomous takeoff and altitude stabilization.
- Intelligent navigation within industrial facilities.
- Static obstacle detection and avoidance.
- Systematic building facade inspection.
- Controlled flight speed and safety margins.
- Real-time position and flight telemetry monitoring.
- Continuous onboard camera streaming.

### Artificial Intelligence and Computer Vision

- YOLO-based structural defect detection.
- Custom deep learning model trained on MBDD2025.
- Multi-class anomaly detection.
- Real-time bounding box visualization.
- Confidence score estimation.
- GPU-accelerated inference using NVIDIA CUDA.
- Multithreaded image acquisition and processing.
- Automatic anomaly tracking and duplicate detection management.

### Industrial 3D Simulation

The inspection environment is developed using Webots and represents an industrial facility covering approximately 9,216 m².

The simulated environment includes:

- Six industrial buildings.
- Twenty-four textured building facades.
- Industrial storage tanks.
- Solar panel installations.
- Industrial chimneys.
- Metallic structures and pipelines.
- Industrial roads and safety markings.
- Perimeter fencing.
- Dedicated drone takeoff area.
- Real structural defect imagery integrated into building facades.

### Automatic Evidence Collection

- Automatic image capture upon anomaly detection.
- Original and annotated image storage.
- Detection timestamps.
- Defect classification and confidence scores.
- Simulated drone position recording.
- Inspection history management.
- Structured detection metadata.

### Local React gallery

SQLite capture history with original and annotated images, confidence scores and drone coordinates.

## Structural Defect Classes

The detection model identifies five categories of structural anomalies.

| Class ID | Class | Description |
|---|---|---|
| 0 | Crack | Structural and surface cracking |
| 1 | Leakage | Water infiltration and leakage |
| 2 | Abscission | Material detachment and surface degradation |
| 3 | Corrosion | Oxidation and material deterioration |
| 4 | Bulge | Surface swelling and deformation |

## System Architecture

```mermaid
flowchart TD
    A[Industrial 3D Environment - Webots] --> B[Autonomous Drone]
    B --> C[Navigation and Obstacle Avoidance]
    B --> D[Camera and Flight Telemetry]
    D --> E[Image Acquisition]
    E --> F[YOLO Deep Learning Model]
    F --> G[Structural Defect Detection]
    G --> H[Tracking and Deduplication]
    H --> I[Automatic Evidence Collection]
    I --> J[(SQLite)]
    J --> K[Python HTTP API]
    K --> L[React gallery]
```

## Dataset

The structural defect detection model is based on the **MBDD2025 Building Defects Dataset**, a dataset dedicated to building surface anomaly detection.

The dataset contains 14,471 images with corresponding annotations covering five structural defect categories.

Real defect images are also used to generate textured industrial facades within the simulation environment.

**Dataset source:** [MBDD2025 Building Defects — Kaggle](https://www.kaggle.com/datasets/mennamahmoudd/mbdd2025-building-defects)

## Installation

### Prerequisites

- Python
- Git
- Webots R2025a
- SQLite (Python)
- NVIDIA GPU with compatible CUDA support (recommended)

### Clone the Repository

```bash
git clone https://github.com/Ettayeb03/Autonomous-Drone-Inspection.git

cd Autonomous-Drone-Inspection
```

### Create a Virtual Environment

```bash
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

### Install Python Dependencies

```bash
pip install -r requirements.txt
```

For GPU acceleration, install a PyTorch distribution compatible with your NVIDIA GPU and CUDA environment.

### Configure the Detection Model

Place the trained model in the following directory:

```text
models/buildings.pt
models/fuites.pt
```

### Generate the Industrial Environment

```bash
python generate_world.py
```

### Launch the project

```powershell
python main.py
```

The inspection interface displays the analyzed camera stream, structural defect detections, flight telemetry, inference performance, and automatic capture statistics.

## Performance and Hardware

The system is designed to support GPU-accelerated real-time inference and efficient image processing.

Development and simulation configuration:

| Component | Specification |
|---|---|
| GPU | NVIDIA Quadro RTX 3000 |
| GPU Memory | 6 GB |
| Operating System | Windows |
| Inference Framework | PyTorch with CUDA |
| Simulation Platform | Webots R2025a |
| Industrial Environment | 96 × 96 m |
| Target Flight Altitude | 2.5 m |
| Target Flight Speed | 0.5 m/s |
| Target Camera Streaming Rate | 15.6 FPS |
| Detection Classes | 5 |

Performance depends on hardware configuration, simulation complexity, image resolution, and model inference settings.

## Application Domains

The platform is designed for potential applications in:

- Industrial infrastructure inspection.
- Manufacturing facilities.
- Construction and civil engineering.
- Energy production facilities.
- Warehouse maintenance.
- Structural health monitoring.
- Preventive maintenance.
- Industrial safety management.

## Engineering Contributions

This project demonstrates the integration of multiple engineering disciplines within a unified intelligent inspection platform:

- Artificial Intelligence and Deep Learning.
- Computer Vision.
- Autonomous Robotics.
- Real-Time Data Processing.
- 3D Simulation.
- Backend Engineering.
- Frontend Development.
- Database Management.
- Software Architecture.
- Industrial Digitalization.

## Limitations and Future Enhancements

The simulation provides a controlled environment for developing and evaluating intelligent inspection workflows.

Potential extensions include:

- Real-world drone deployment.
- Integration with physical drone flight controllers.
- LiDAR and depth sensor integration.
- SLAM-based navigation.
- Dynamic obstacle avoidance.
- Three-dimensional defect localization.
- Multi-drone inspection coordination.
- Cloud-based inspection management.
- Predictive maintenance models.
- Digital twin integration.



**Academic Year:** 2026–2027

## Acknowledgments

Special thanks to our academic supervisor and EMSI for their guidance and support throughout this engineering project.

We also acknowledge the open-source communities behind Webots, Ultralytics, PyTorch, OpenCV, React and SQLite, as well as the contributors to the MBDD2025 dataset.

---

**Autonomous Drone Inspection — Bringing Artificial Intelligence and Autonomous Robotics Together for Smarter Industrial Maintenance.**
