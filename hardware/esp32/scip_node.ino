/**
 * Smart Campus Intelligence Platform (SCIP) - ESP32 Smart Classroom & RFID Node
 *
 * Hardware:
 *  - ESP32 DevKit v1
 *  - MFRC522 RFID Reader (SPI)
 *  - HC-SR501 PIR Motion Sensor (Activity detection only - not headcount)
 *  - SSD1306 128x64 I2C OLED Display
 *  - Active Piezo Buzzer
 *  - Optional DHT22 Temperature/Humidity Sensor
 *
 * Features:
 *  - Real-time RFID UID scanning with server authentication (X-Device-ID + X-Device-Key)
 *  - Local OLED visual + Buzzer audio feedback for Granted / Duplicate / Blocked / Queued
 *  - LittleFS offline scan buffering when Wi-Fi or backend is unreachable
 *  - Automatic batch synchronization (/api/iot/rfid/sync-batch) upon reconnect
 *  - Periodic device health heartbeat (/api/iot/heartbeat)
 *  - PIR motion/activity telemetry (/api/iot/sensors/event)
 *  - Optional MQTT telemetry publishing
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <SPI.h>
#include <Wire.h>
#include <MFRC522.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>
#include <LittleFS.h>
#include <time.h>

#if USE_MQTT
#include <PubSubClient.h>
#endif

#include "config.h"

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OFFLINE_QUEUE_PATH "/rfid_queue.jsonl"

MFRC522 rfid(RC522_SS_PIN, RC522_RST_PIN);
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

#if USE_MQTT
WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);
#endif

unsigned long lastHeartbeatMs = 0;
unsigned long lastPirReportMs = 0;
unsigned long lastOfflineSyncMs = 0;
unsigned long lastScanMs = 0;
String lastScannedUid = "";
bool rfidHealthy = false;

void beepSuccess() {
  digitalWrite(BUZZER_PIN, HIGH); delay(120);
  digitalWrite(BUZZER_PIN, LOW);
}

void beepError() {
  for (int i = 0; i < 3; i++) {
    digitalWrite(BUZZER_PIN, HIGH); delay(90);
    digitalWrite(BUZZER_PIN, LOW); delay(70);
  }
}

void beepQueued() {
  digitalWrite(BUZZER_PIN, HIGH); delay(60);
  digitalWrite(BUZZER_PIN, LOW); delay(50);
  digitalWrite(BUZZER_PIN, HIGH); delay(60);
  digitalWrite(BUZZER_PIN, LOW);
}

void showOled(const String& line1, const String& line2, const String& line3 = "") {
  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 4);
  display.println("SCIP Campus Node");
  display.drawLine(0, 15, 127, 15, SSD1306_WHITE);
  display.setCursor(0, 22);
  display.println(line1);
  display.setCursor(0, 36);
  display.println(line2);
  if (line3.length() > 0) {
    display.setCursor(0, 50);
    display.println(line3);
  }
  display.display();
}

String getIsoTimestamp() {
  struct tm timeinfo;
  if (!getLocalTime(&timeinfo, 100)) {
    return String("uptime:") + String(millis() / 1000);
  }
  char buf[32];
  strftime(buf, sizeof(buf), "%Y-%m-%dT%H:%M:%SZ", &timeinfo);
  return String(buf);
}

String uidToHex(MFRC522::Uid* uid) {
  String out = "";
  for (byte i = 0; i < uid->size; i++) {
    if (uid->uidByte[i] < 0x10) out += "0";
    out += String(uid->uidByte[i], HEX);
    if (i < uid->size - 1) out += ":";
  }
  out.toUpperCase();
  return out;
}

bool appendOfflineScan(const String& cardUid) {
  File f = LittleFS.open(OFFLINE_QUEUE_PATH, FILE_APPEND);
  if (!f) return false;
  StaticJsonDocument<256> doc;
  doc["card_uid"] = cardUid;
  doc["scanned_at"] = getIsoTimestamp();
  doc["offline_buffered"] = true;
  String line;
  serializeJson(doc, line);
  f.println(line);
  f.close();
  return true;
}

void syncOfflineQueue() {
  if (WiFi.status() != WL_CONNECTED || !LittleFS.exists(OFFLINE_QUEUE_PATH)) return;

  File f = LittleFS.open(OFFLINE_QUEUE_PATH, FILE_READ);
  if (!f) return;

  StaticJsonDocument<4096> payload;
  JsonArray scans = payload.createNestedArray("scans");
  int count = 0;
  while (f.available() && count < 25) {
    String line = f.readStringUntil('\n');
    line.trim();
    if (line.length() == 0) continue;
    StaticJsonDocument<256> item;
    if (deserializeJson(item, line) == DeserializationError::Ok) {
      scans.add(item.as<JsonObject>());
      count++;
    }
  }
  f.close();

  if (count == 0) {
    LittleFS.remove(OFFLINE_QUEUE_PATH);
    return;
  }

  HTTPClient http;
  String url = String(SCIP_API_BASE_URL) + "/api/iot/rfid/sync-batch";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-ID", SCIP_DEVICE_ID);
  http.addHeader("X-Device-Key", SCIP_DEVICE_KEY);

  String body;
  serializeJson(payload, body);
  int code = http.POST(body);
  http.end();

  if (code >= 200 && code < 300) {
    LittleFS.remove(OFFLINE_QUEUE_PATH);
    showOled("Offline Sync OK", String(count) + " scans synced");
  }
}

void sendHeartbeat() {
  if (WiFi.status() != WL_CONNECTED) return;

  HTTPClient http;
  String url = String(SCIP_API_BASE_URL) + "/api/iot/heartbeat";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-ID", SCIP_DEVICE_ID);
  http.addHeader("X-Device-Key", SCIP_DEVICE_KEY);

  StaticJsonDocument<256> doc;
  doc["rfid_status"] = rfidHealthy ? "online" : "error";
  doc["pir_status"] = "online";
  doc["rssi"] = WiFi.RSSI();
  doc["uptime_seconds"] = millis() / 1000;
  doc["firmware_version"] = "scip-esp32-1.0.0";

  String body;
  serializeJson(doc, body);
  http.POST(body);
  http.end();
}

void sendPirEvent(bool motionDetected) {
  if (WiFi.status() != WL_CONNECTED) return;

  HTTPClient http;
  String url = String(SCIP_API_BASE_URL) + "/api/iot/sensors/event";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-ID", SCIP_DEVICE_ID);
  http.addHeader("X-Device-Key", SCIP_DEVICE_KEY);

  StaticJsonDocument<256> doc;
  doc["sensor_type"] = "pir_motion";
  doc["motion_detected"] = motionDetected;
  doc["activity_label"] = motionDetected ? "activity_detected" : "idle";
  doc["note"] = "PIR detects motion/activity only, not headcount";

  String body;
  serializeJson(doc, body);
  http.POST(body);
  http.end();
}

void handleRfidScan(const String& cardUid) {
  if (WiFi.status() != WL_CONNECTED) {
    if (appendOfflineScan(cardUid)) {
      beepQueued();
      showOled("OFFLINE BUFFERED", cardUid, "Will auto-sync");
    } else {
      beepError();
      showOled("STORAGE ERROR", cardUid);
    }
    return;
  }

  HTTPClient http;
  String url = String(SCIP_API_BASE_URL) + "/api/iot/rfid/scan";
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.addHeader("X-Device-ID", SCIP_DEVICE_ID);
  http.addHeader("X-Device-Key", SCIP_DEVICE_KEY);

  StaticJsonDocument<256> reqDoc;
  reqDoc["card_uid"] = cardUid;
  reqDoc["scanned_at"] = getIsoTimestamp();
  String body;
  serializeJson(reqDoc, body);

  int httpCode = http.POST(body);
  if (httpCode <= 0) {
    http.end();
    appendOfflineScan(cardUid);
    beepQueued();
    showOled("SERVER UNREACHABLE", cardUid, "Buffered locally");
    return;
  }

  String resp = http.getString();
  http.end();

  StaticJsonDocument<512> respDoc;
  if (deserializeJson(respDoc, resp) != DeserializationError::Ok) {
    beepError();
    showOled("INVALID RESPONSE", cardUid);
    return;
  }

  String status = respDoc["status"] | "error";
  String message = respDoc["message"] | "Unknown response";
  String studentName = respDoc["student_name"] | "";

  if (status == "recorded" || status == "ok") {
    beepSuccess();
    showOled("ATTENDANCE OK", studentName.length() > 0 ? studentName : cardUid, message);
  } else if (status == "duplicate") {
    beepQueued();
    showOled("ALREADY SCANNED", studentName.length() > 0 ? studentName : cardUid, message);
  } else {
    beepError();
    showOled("ACCESS DENIED", cardUid, message);
  }
}

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  showOled("Connecting Wi-Fi", WIFI_SSID);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
    delay(400);
  }
  if (WiFi.status() == WL_CONNECTED) {
    configTime(0, 0, "pool.ntp.org", "time.nist.gov");
    showOled("Wi-Fi Connected", WiFi.localIP().toString(), "Ready for RFID");
  } else {
    showOled("Offline Mode", "Buffering enabled", "Ready for RFID");
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIR_SENSOR_PIN, INPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  Wire.begin(OLED_SDA_PIN, OLED_SCL_PIN);
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  showOled("Booting SCIP...", SCIP_DEVICE_ID);

  LittleFS.begin(true);
  SPI.begin();
  rfid.PCD_Init();
  byte version = rfid.PCD_ReadRegister(rfid.VersionReg);
  rfidHealthy = (version != 0x00 && version != 0xFF);

  connectWifi();
  sendHeartbeat();
}

void loop() {
  unsigned long now = millis();

  if (now - lastHeartbeatMs >= HEARTBEAT_INTERVAL_MS) {
    lastHeartbeatMs = now;
    sendHeartbeat();
  }

  if (now - lastOfflineSyncMs >= OFFLINE_SYNC_INTERVAL_MS) {
    lastOfflineSyncMs = now;
    syncOfflineQueue();
  }

  // PIR Motion / Classroom Activity Detection (NOT headcount)
  if (digitalRead(PIR_SENSOR_PIN) == HIGH && (now - lastPirReportMs >= PIR_COOLDOWN_MS)) {
    lastPirReportMs = now;
    sendPirEvent(true);
  }

  // RFID Card Scan
  if (rfid.PICC_IsNewCardPresent() && rfid.PICC_ReadCardSerial()) {
    String uid = uidToHex(&rfid.uid);
    if (uid != lastScannedUid || (now - lastScanMs >= SCAN_DEBOUNCE_MS)) {
      lastScannedUid = uid;
      lastScanMs = now;
      handleRfidScan(uid);
    }
    rfid.PICC_HaltA();
    rfid.PCD_StopCrypto1();
  }

  delay(50);
}
