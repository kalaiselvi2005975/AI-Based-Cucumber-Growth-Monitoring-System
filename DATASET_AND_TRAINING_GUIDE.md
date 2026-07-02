# Own Dataset to Training to Deployment Guide

This guide explains the full process:

1. collect your own cucumber images
2. label them for object detection
3. train YOLO model
4. export and include model in this project
5. validate end-to-end pipeline

---

## 1) Dataset Planning (Before Capture)

Define classes first. For this project, minimum:

- `cucumber`

If needed later, you can add:

- `flower`
- `leaf_disease`
- `small_cucumber`
- `harvest_ready_cucumber`

For now, keep it simple with one class (`cucumber`) to get stable training quickly.

Target dataset size:

- Minimum: 500 labeled images
- Good: 1500+ labeled images
- Better robustness: 3000+ images

Capture diversity:

- morning/noon/evening lighting
- shadow and bright sunlight
- different camera distances
- occlusion (leaf behind fruit)
- multiple cucumber sizes
- multiple angles (top/left/right/front)

---

## 2) Folder Structure for Raw Data

Create these folders:

```text
dataset/
  raw_images/
  selected_images/
  labels_yolo/
```

Suggested flow:

- store all captured images in `dataset/raw_images`
- pick useful clear/varied images into `dataset/selected_images`
- create label files in YOLO format into `dataset/labels_yolo`

---

## 3) Annotation (Labeling)

Use any annotation tool that supports YOLO format:

- [LabelImg](https://github.com/HumanSignal/labelImg)
- [CVAT](https://www.cvat.ai/)
- [Roboflow](https://roboflow.com/)

Labeling rules:

- draw tight bounding box around visible cucumber area
- avoid very loose boxes
- include partially visible cucumbers (important for real farms)
- do not label background objects as cucumber
- class id for cucumber should be `0`

YOLO label file format (`.txt`):

```text
class_id x_center y_center width height
```

Values must be normalized between `0` and `1`.

---

## 4) Train/Val/Test Split

Split images and labels:

- train: 70%
- val: 20%
- test: 10%

Final expected structure:

```text
dataset/
  images/
    train/
    val/
    test/
  labels/
    train/
    val/
    test/
  data.yaml
```

Create `dataset/data.yaml`:

```yaml
path: dataset
train: images/train
val: images/val
test: images/test
names:
  0: cucumber
```

---

## 5) Install Training Dependency

In project root (`C:\Users\Asus\iot_ai_cucumber_project`):

```powershell
.\.venv\Scripts\Activate.ps1
pip install ultralytics
```

Optional verify:

```powershell
yolo checks
```

---

## 6) Train YOLO Model

Run training command:

```powershell
yolo detect train data=dataset/data.yaml model=yolov8n.pt epochs=100 imgsz=640 batch=16 project=runs\cucumber name=exp1
```

Notes:

- `yolov8n.pt` is lightweight and fast
- if GPU is strong, you can use `yolov8s.pt` for better accuracy
- increase epochs (150-300) for better convergence if dataset is large

Training outputs usually in:

`runs\cucumber\exp1\weights\best.pt`

---

## 7) Validate and Test

Validate model:

```powershell
yolo detect val model=runs\cucumber\exp1\weights\best.pt data=dataset/data.yaml
```

Predict on test images:

```powershell
yolo detect predict model=runs\cucumber\exp1\weights\best.pt source=dataset\images\test save=True
```

Check:

- mAP50 / mAP50-95
- precision / recall
- false positives and missed fruits

---

## 8) Include Trained Model in This Project

Copy trained best model:

```powershell
copy runs\cucumber\exp1\weights\best.pt models\yolo\cucumber.pt
```

Your project already reads:

- `vision.yolo_model_path: "models/yolo/cucumber.pt"`

So this is the exact location needed.

---

## 9) Switch Project to Real Mode

Update `configs/settings.yaml`:

- `project.mode: "hardware"` (if you are moving to real deployment)
- `sensors.source: "esp32"` (if using ESP32 API)
- keep `vision.yolo_model_path` pointing to trained model
- optionally set `vision.use_mock_when_missing: false`

Then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

---

## 10) Recommended Improvement Cycle

Use this loop:

1. collect new failure cases from field
2. add and relabel those images
3. retrain from previous best or base model
4. replace `models/yolo/cucumber.pt`
5. run pipeline and compare detection quality

This iterative loop gives stable real-world performance.

---

## 11) Practical Tips (Important)

- Keep class definitions consistent (do not rename class mid-project)
- Avoid noisy labels (label quality matters more than model size)
- Use balanced images (close/far, clear/occluded, day/evening)
- Save one untouched test set for true final evaluation
- If overfitting, add augmentation and more diverse images

---

## 12) When to Include Training in Your Project Timeline

Good timeline:

1. run simulation pipeline first (already done)
2. prepare camera + collection process
3. collect and label first batch
4. train v1 model
5. integrate into `models/yolo/cucumber.pt`
6. run full pipeline with real detections
7. field test and retrain v2

This way, your project moves from template -> usable model -> production workflow.
