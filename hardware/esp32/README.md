# SCIP ESP32 Smart Classroom & RFID Hardware Guide

## 1. Bill of Materials
- **ESP32 DevKit v1** (Wi-Fi + SPI + I2C + GPIO)
- **MFRC522 13.56MHz RFID Reader** + MIFARE Classic 1K / NTAG cards
- **SSD1306 0.96" I2C OLED Display** (128x64, 3.3V)
- **HC-SR501 PIR Motion Sensor** (for classroom *activity detection*, not headcount)
- **Active Piezo Buzzer** (3.3V-5V)
- **Optional**: DHT22 (Temperature & Humidity), BH1750 (Ambient Light I2C)
- **Power**: Regulated 5V 2A USB-C / buck converter supply

## 2. Pinout & Wiring Table

| Peripheral | Pin | ESP32 GPIO | Notes |
|---|---|---|---|
| **RC522** | SDA (SS) | GPIO 5 | SPI Chip Select |
| **RC522** | SCK | GPIO 18 | SPI Clock |
| **RC522** | MOSI | GPIO 23 | SPI MOSI |
| **RC522** | MISO | GPIO 19 (or remap OLED SCL to 17) | Note: If using default SPI MISO on GPIO 19, move OLED SCL to GPIO 22 and RC522 RST to GPIO 17! |
| **RC522** | RST | GPIO 17 (recommended) / 22 | Reset |
| **RC522** | 3.3V / GND | 3.3V / GND | **Do NOT connect RC522 to 5V** |
| **OLED SSD1306** | SDA | GPIO 21 | I2C Data |
| **OLED SSD1306** | SCL | GPIO 22 | I2C Clock |
| **OLED SSD1306** | VCC / GND | 3.3V / GND | 0x3C I2C address |
| **PIR HC-SR501** | OUT | GPIO 27 | Digital motion high (3.3V logic) |
| **PIR HC-SR501** | VCC / GND | 5V (VIN) / GND | 5V power recommended |
| **Active Buzzer** | + / - | GPIO 25 / GND | Short/triple/double tone feedback |

> **Important Wiring Note**: Standard ESP32 VSPI uses `MOSI=23, MISO=19, SCK=18, SS=5`. Connect OLED `SCL` to `GPIO 22`, OLED `SDA` to `GPIO 21`, and RC522 `RST` to `GPIO 17` to avoid any pin conflict on `GPIO 19`.

## 3. Connection Diagram

```mermaid
flowchart LR
    ESP32["ESP32 DevKit v1"]
    RC522["MFRC522 RFID Reader (3.3V SPI)"]
    OLED["SSD1306 OLED (I2C 0x3C)"]
    PIR["HC-SR501 PIR Motion Sensor"]
    BUZ["Active Piezo Buzzer"]
    API["SCIP FastAPI Backend (HTTPS / MQTT)"]

    RC522 <-->|"SDA=5, SCK=18, MOSI=23, MISO=19, RST=17"| ESP32
    OLED <-->|"SDA=21, SCL=22"| ESP32
    PIR -->|"OUT=27 (Activity Detection)"| ESP32
    ESP32 -->|"GPIO 25"| BUZ
    ESP32 <-->|"Wi-Fi + X-Device-ID / X-Device-Key"| API
```

## 4. Security & Verification Policy
- Each ESP32 authenticates using `X-Device-ID` and a provisioned secret `X-Device-Key` (never hardcoded globally).
- An RFID card scan confirms card presence, **not** physical identity by itself. High-stakes sessions can enable `requires_supervised_verification=true`, marking scans as pending faculty/PIN confirmation in the Faculty Live Attendance console.
- PIR sensors report motion/activity state (`activity_detected` / `idle`), never exact student headcount.
