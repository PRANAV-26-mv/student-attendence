# SCIP ESP32 Hardware Integration Guide (Modules 1, 2 & 3)

## 1. Hardware Modules Mapping
- **Module 1 — Smart Digital Library & Research Recommendation System**: ESP32, RC522 RFID Reader, RFID Book Tags & Student Cards, SSD1306 OLED Display, Active Buzzer (`/api/iot/library/scan` or `/api/iot/shared/tap`).
- **Module 2 — Student Progress, Faculty Interaction & Academic Communication Portal**: Laptop/PC Web Portal + Shared ESP32 & RC522 RFID Reader + RFID Student ID Cards (`/api/iot/shared/tap` -> WebSocket `student.kiosk_checkin`).
- **Module 3 — Smart Academic Resource Planning & Timetable Management System**: ESP32, HC-SR501 PIR Motion Sensor, Green/Red/Amber LED Indicators, SSD1306 OLED Display (`/api/iot/sensors/event`).

## 2. Pinout & Wiring Table (ESP32 DevKit v1)

| Peripheral | Pin | ESP32 GPIO | Module | Notes |
|---|---|---|---|---|
| **RC522** | SDA (SS) | GPIO 5 | 1 & 2 (Shared) | SPI Chip Select |
| **RC522** | SCK | GPIO 18 | 1 & 2 (Shared) | SPI Clock |
| **RC522** | MOSI | GPIO 23 | 1 & 2 (Shared) | SPI MOSI |
| **RC522** | MISO | GPIO 19 | 1 & 2 (Shared) | SPI MISO |
| **RC522** | RST | GPIO 17 | 1 & 2 (Shared) | Reset |
| **RC522** | 3.3V / GND | 3.3V / GND | 1 & 2 (Shared) | **Do NOT connect RC522 to 5V** |
| **OLED SSD1306** | SDA / SCL | GPIO 21 / 22 | 1 & 3 | I2C (`0x3C`) |
| **Active Buzzer** | + / - | GPIO 25 / GND | 1 & 2 | Short/double/triple feedback tones |
| **PIR HC-SR501** | OUT | GPIO 27 | 3 | Motion/activity detection only (not headcount) |
| **Green LED** | Anode (+ 220Ω) | GPIO 26 | 3 | `available` (Room Free) |
| **Red LED** | Anode (+ 220Ω) | GPIO 32 | 3 | `occupied` (PIR Motion Detected) |
| **Amber LED** | Anode (+ 220Ω) | GPIO 33 | 3 | `idle_waste` (Scheduled/Active with No Motion) |
| **Mode Button** | Signal | GPIO 14 | 1 & 2 | Optional pushbutton (`INPUT_PULLUP`) to cycle `auto` / `library` / `progress` |

## 3. Connection Diagram

```mermaid
flowchart LR
    ESP32["ESP32 DevKit v1"]
    RC522["MFRC522 RFID Reader (Modules 1 & 2 Shared)"]
    OLED["SSD1306 OLED (Modules 1 & 3)"]
    BUZ["Active Buzzer (Module 1)"]
    PIR["HC-SR501 PIR Sensor (Module 3)"]
    LEDS["Green/Red/Amber LEDs (Module 3)"]
    API["SCIP FastAPI Backend + WebSocket -> Laptop/PC Portals"]

    RC522 <-->|"SPI: 5,18,23,19,17"| ESP32
    OLED <-->|"I2C: 21,22"| ESP32
    ESP32 -->|"GPIO 25"| BUZ
    PIR -->|"GPIO 27"| ESP32
    ESP32 -->|"GPIO 26,32,33"| LEDS
    ESP32 <-->|"Wi-Fi + X-Device-ID / X-Device-Key"| API
```
