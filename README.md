# Automated 2-Axis Plate Dimension, Skew & Thickness Scanner

**Hardware Hackathon 4.0 Submission**

An automated, low-cost two-axis (X-Y) inspection and alignment system built on the **PCBCUPID GLYPH C3 (ESP32-C3)**. Designed for laser-cutting and waterjet fabrication workflows, it automatically scans sheet metal or rigid plate stock to measure true X-Y dimensions, sheet thickness, and placement skew angle—helping operators eliminate manual alignment errors and material waste without expensive vision systems.

---

## 🎯 Problem Statement & Target Users

### The Problem
In small- and medium-scale laser cutting and waterjet workshops, operators manually align raw sheet metal plates on the machine bed. If a sheet is placed at a slight skew angle or its exact dimensions and thickness aren't verified before cutting, jobs suffer from:
* Ruined cuts that run off the edge of the stock.
* Manual measurement delays using calipers and tape measures.
* High costs of commercial optical or laser-triangulation inspection systems.

### Target Users
* **Small & Medium Fabrication Workshops:** Job shops running CO₂/fiber laser cutters or abrasive waterjets.
* **Rapid Prototyping Labs & Makerspaces:** Operators verifying sheet stock dimensions and squareness before starting CNC/laser runs.

---

## ⚙️ How It Works (System Architecture)

1. **Automated Boundary & Skew Detection (X & Y Axes):**
   * Two BO DC motors driven by a dual-channel **TB6612FNG** driver move ultrasonic sensor carriages along adjacent X and Y axes.
   * Each side sensor monitors a **200 mm** background reference distance. When the reading drops below the trigger threshold (`< 185 mm`), the system latches the plate's **start boundary ($d_1$)** and starts a precision travel timer.
   * When the reading returns to the background reference (`>= 185 mm`), the system latches the **end boundary ($d_2$)** and computes:
     * **Skew Angle:** $\theta = \arctan\left(\frac{d_2 - d_1}{L_{\text{scan}}}\right)$
     * **True Geometric Plate Length:** $L_{\text{true}} = \sqrt{L_{\text{scan}}^2 + (d_2 - d_1)^2}$
2. **Non-Contact Thickness Measurement (Z-Axis):**
   * A third top-down ultrasonic sensor mounted at a fixed reference height (`150 mm`) above the bed continuously subtracts the measured distance from the table height to determine sheet thickness.
3. **Real-Time Operator Interface:**
   * A **0.96" I2C OLED** displays live sensor distances, scan progress, final X × Y dimensions, X/Y skew angles, and thickness, controlled via a compact **membrane keypad**.

---

## 🛠️ Bill of Materials (BOM)

| Component | Qty | Specification / Notes |
| :--- | :---: | :--- |
| **Microcontroller** | 1 | PCBCUPID GLYPH C3 (ESP32-C3, 3.3V logic) |
| **Ultrasonic Sensors** | 3 | 3.3V-compatible HC-SR04P / US-100 (X-axis, Y-axis, Top Z-axis) |
| **Motor Driver** | 1 | TB6612FNG Dual-Channel H-Bridge Motor Driver |
| **DC Motors** | 2 | Geared BO Motors (X-axis and Y-axis linear drive) |
| **Display** | 1 | 0.96" 128×64 I2C SSD1306 OLED Display (`0x3C`) |
| **Input Keypad** | 1 | 4×4 Matrix Membrane Keypad (wired for Start & Emergency Stop) |
| **Power Supply** | 1 | 12V DC Battery (PWM capped in firmware at `125/255` for 6V motor safety) |
| **Mechanical Frame** | 1 | 3D-Printed PLA Sensor Mounts, Target Flags & Linear Carriages |

---

## 🔌 Wiring & Pinout (PCBCUPID GLYPH C3)

All 3 ultrasonic `TRIG` pins are tied together to `D2` (`GPIO2`) and polled sequentially to avoid cross-talk while saving GPIO pins.

| GLYPH C3 Pin | GPIO | Connected Module & Pin | Function |
| :--- | :--- | :--- | :--- |
| **`3V3`** | Power | OLED `VDD`, 3× Ultrasonic `VCC`, TB6612FNG `VCC` & `STB` | 3.3V Power & Driver Enable |
| **`GND`** | Ground | OLED `GND`, 3× Ultrasonic `GND`, TB6612FNG `GND`, Keypad Pin 1 | Common System Ground |
| **`D0`** | `IO0` | Keypad Pin 5 (Button `1`) | Start Automated X-Y Scan |
| **`D1`** | `IO1` | Keypad Pin 6 (Button `2`) | Emergency Stop & Reset |
| **`D2`** | `IO2` | All 3× Ultrasonic `TRIG` (Shared) | Shared Trigger Pulse |
| **`D3`** | `IO3` | Ultrasonic 1 `ECHO` (X-Plane) | X-Axis Boundary & Skew Sensing |
| **`A2`** | `IO18` | Ultrasonic 2 `ECHO` (Y-Plane) | Y-Axis Boundary & Skew Sensing |
| **`TX`** | `IO21` | Ultrasonic 3 `ECHO` (Top-Down) | Sheet Thickness Subtraction |
| **`SDA`** | `IO4` | OLED `SDA` | I2C Display Data |
| **`SCL`** | `IO5` | OLED `SCK` | I2C Display Clock |
| **`MO`** | `IO6` | TB6612FNG `PWMA` | X-Motor PWM Speed (`<= 125`) |
| **`MI`** | `IO7` | TB6612FNG `AIN1` | X-Motor Direction 1 |
| **`RX`** | `IO20` | TB6612FNG `AIN2` | X-Motor Direction 2 |
| **`SCK`** | `IO10` | TB6612FNG `PWMB` | Y-Motor PWM Speed (`<= 125`) |
| **`A3`** | `IO19` | TB6612FNG `BIN1` | Y-Motor Direction 1 |
| **`D9`** | `IO9` | TB6612FNG `BIN2` | Y-Motor Direction 2 *(Keep floating at boot)* |

---

## 🚀 Build & Firmware Setup Instructions

1. **Hardware Assembly:**
   * Mount the X and Y carriages orthogonally at a `200 mm` reference distance from the background backstop.
   * Mount the Z-axis ultrasonic sensor `150 mm` above the bare work surface.
   * Connect the 12V battery to `VM` and `GND` on the TB6612FNG green screw terminal, and wire the two BO motors to `AO-1/AO-2` and `BO-1/BO-2`.
2. **Arduino IDE Setup:**
   * Install the **ESP32 Board Package** and select **ESP32C3 Dev Module** (or **GLYPHC3**).
   * Install libraries via Library Manager: **`Adafruit SSD1306`** and **`Adafruit GFX Library`**.
   * Set **Tools → USB CDC On Boot: `Enabled`**, **Flash Mode: `DIO`**, and **Upload Speed: `115200`**.
3. **Calibration & Upload:**
   * Update `SPEED_X_MM_PER_SEC`, `SPEED_Y_MM_PER_SEC`, `REF_DIST_X_MM`, `REF_DIST_Y_MM`, and `TABLE_HEIGHT_MM` in `/firmware/PlateScanner.ino` to match your mechanical frame.
   * Upload the firmware and press **`1`** on the keypad to run an automated scan.

---

## ⚠️ Current Limitations & Future Improvements

* **Acoustic Diffraction on Thin Edges:** 40 kHz ultrasonic waves (`~8.5 mm` wavelength) diffract around bare 1–5 mm plate edges. Current prototype uses clip-on/carriage flat target flags on the X and Y edges; future revisions will replace side ultrasonics with background-suppression laser Time-of-Flight (ToF) sensors.
* **Open-Loop Travel Estimation:** Travel distance ($L_{\text{scan}}$) is currently calculated using calibrated motor speed $\times$ time. Adding optical wheel encoders or stepper motors will eliminate speed drift under varying battery voltage.
* **Thickness Resolution:** Standard ultrasonic sensors exhibit $\pm 1\text{–}2\text{ mm}$ jitter, making thickness measurement reliable for plates $\ge 3\text{ mm}$.

---

## 📂 Repository Deliverables & Links

* **Firmware Source Code:** [`/firmware/PlateScanner.ino`](./firmware/)
* **FirmGen Chat & Task Plan:** [`/firmgen/chat_export.txt`](./firmgen/) - Exported chat from FirmGen showing plan and iteration history
* **PCB Design & Gerbers:** [EasyEDA Project Link](https://www.eeda.io/) *(Update with your public project URL)* | Gerber files to be added
* **3D CAD Models (`.STEP`):** [`/cad/inspection-platform-sample.step`](./cad/) - CAD model for the inspection platform
* **Project & Team Photos:** - 4 progress photos included in repository (HDR images)
* **Demo Video (1–2 Min Walkthrough):** [Watch Demo Video](https://www.youtube.com/shorts/IvPzQJtVQR0?si=fV17nOlihtBYGSue) - Sample reference video

---

## 👥 Team

* **[Member 1 Name]** – Hardware & Embedded Firmware
* **[Member 2 Name]** – Mechanical 3D Design & Assembly
* **[Member 3 Name]** – Testing, Calibration & Documentation
