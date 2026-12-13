# Autonomous Drone Inspection — AI-Powered Industrial Inspection

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![YOLO](https://img.shields.io/badge/YOLO-Computer_Vision-00FFFF?style=for-the-badge)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=for-the-badge&logo=pytorch&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=for-the-badge&logo=opencv&logoColor=white)
![Webots](https://img.shields.io/badge/Webots-R2025a-orange?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)
![CUDA](https://img.shields.io/badge/CUDA-76B900?style=for-the-badge&logo=nvidia&logoColor=white)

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

The inspection environment is developed using Webots and represents an industrial facility covering approximately 6,400 m².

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

### Web-Based Inspection Platform

- Centralized inspection dashboard.
- Mission management.
- Real-time inspection monitoring.
- Detection history and image gallery.
- Advanced search and filtering.
- Interactive charts and statistics.
- Defect classification analysis.
- Automated PDF inspection reports.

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
    I --> J[FastAPI Backend]
    J <--> K[(PostgreSQL Database)]
    J --> L[React Dashboard]
    L --> M[Mission Management]
    L --> N[Analytics and Visualization]
    L --> O[PDF Inspection Reports]
```

## Technology Stack

| Component | Technologies |
|---|---|
| Programming Language | Python, TypeScript |
| Artificial Intelligence | YOLO, Ultralytics |
| Deep Learning | PyTorch |
| Computer Vision | OpenCV |
| Numerical Computing | NumPy |
| GPU Acceleration | NVIDIA CUDA |
| Robotics Simulation | Webots R2025a |
| Backend | FastAPI |
| Frontend | React, TypeScript |
| UI Framework | Tailwind CSS |
| Data Visualization | Recharts |
| Database | PostgreSQL |
| API Architecture | REST API |
| Version Control | Git, GitHub |

## Dataset

The structural defect detection model is based on the **MBDD2025 Building Defects Dataset**, a dataset dedicated to building surface anomaly detection.

The dataset contains 14,471 images with corresponding annotations covering five structural defect categories.

Real defect images are also used to generate textured industrial facades within the simulation environment.

**Dataset source:** [MBDD2025 Building Defects — Kaggle](https://www.kaggle.com/datasets/mennamahmoudd/mbdd2025-building-defects)

## Inspection Workflow

1. Initialize an inspection mission.
2. Launch the autonomous drone within the industrial environment.
3. Navigate around industrial structures while avoiding obstacles.
4. Acquire images through the onboard camera.
5. Process images using the YOLO detection model.
6. Identify and classify structural defects.
7. Capture and store inspection evidence.
8. Centralize detection results and mission metadata.
9. Visualize inspection statistics through the web dashboard.
10. Generate a structured inspection report.

## Project Structure

```text
Autonomous-Drone-Inspection/
│
├── controllers/
│   └── drone_controller/
│       └── drone_controller.py
│
├── worlds/
│   ├── drone_world.wbt
│   ├── world_obstacles.json
│   ├── defect_positions.json
│   └── textures/
│       └── defects/
│           ├── crack/
│           ├── leakage/
│           ├── abscission/
│           ├── corrosion/
│           └── bulge/
│
├── models/
│   └── buildings.pt
│
├── backend/
│
├── frontend/
│
├── tests/
│
├── docs/
│
├── resultats_camera/
│
├── generate_world.py
├── inspect_yolo.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Installation

### Prerequisites

- Python
- Git
- Webots R2025a
- Node.js and npm
- PostgreSQL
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
```

### Generate the Industrial Environment

```bash
python generate_world.py
```

### Launch the Simulation

Open the following world in Webots:

```text
worlds/drone_world.wbt
```

Start the simulation.

### Launch the AI Inspection System

```bash
python inspect_yolo.py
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
| Industrial Environment | 80 × 80 m |
| Target Flight Altitude | 2.5 m |
| Target Flight Speed | 0.3 m/s |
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

We also acknowledge the open-source communities behind Webots, Ultralytics, PyTorch, OpenCV, FastAPI, React, and PostgreSQL, as well as the contributors to the MBDD2025 dataset.

---

**Autonomous Drone Inspection — Bringing Artificial Intelligence and Autonomous Robotics Together for Smarter Industrial Maintenance.**