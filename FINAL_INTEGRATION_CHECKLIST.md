# 🏆 Final Integration Checklist (One-Page Step-by-Step)

Follow this list to set up your websites with the correct names and fields.

---

## 🟢 1. ThingSpeak (IoT Charts)
*Goal: See Temperature, Humidity, and Cucumber Size graphs.*
1.  **Login**: [ThingSpeak.com](https://thingspeak.com).
2.  **Channel Name**: `Cucumber Smart Monitor`
3.  **Field Details (MUST match this order)**:
    - **Field 1**: `Temperature`
    - **Field 2**: `Humidity`
    - **Field 3**: `Cucumber Size (cm)`
    - **Field 4**: `Days to Harvest`
4.  **Action**: Copy the **Write API Key** and your **Channel ID**.
5.  **Edit File**: Open `configs/settings.yaml` and paste them in.

---

## 🔵 2. Firebase Database (History)
*Goal: Save the growth history of your plants automatically.*
1.  **Console**: [Firebase Console](https://console.firebase.google.com).
2.  **Project Name**: `Cucumber-AI-System`
3.  **Database**: Click **Realtime Database** -> **Create Database**.
4.  **Database Rules**: Change `.read` and `.write` to `true`.
5.  **Security Key**:
    - Project Settings (⚙️) -> Service Accounts -> Generate Private Key.
    - **Download** the file.
    - **Rename** it to `firebase_key.json`.
    - **Move** it to your main project folder.

---

## 🟡 3. Roboflow (AI Training)
*Goal: Teach the AI what a cucumber looks like.*
1.  **Website**: [Roboflow.com](https://roboflow.com).
2.  **Project Name**: `Cucumber Detection` (Object Detection).
3.  **Annotate**: Draw boxes around cucumbers and label them `cucumber`.
4.  **Export**: Select **YOLOv8** format.
5.  **Train**: Use the link in your `TRAIN_MY_MODEL.bat` to start training.
6.  **Deploy**: Move the finished `best.pt` to `models/yolo/cucumber.pt`.

---

## 🔴 4. Hardware (The Final Link)
- **ESP32 Code**: Upload the **`ESP32_MASTER_CONTROLLER.ino`** file.
- **Connection**: Follow the wiring in **`HELP_HARDWARE.md`**.
- **Run System**: Use `streamlit run src/dashboard.py` to watch your project in action!

---

### ✅ Checklist Complete?
When all boxes above are checked, your system will be a professional AI-IoT farm!
