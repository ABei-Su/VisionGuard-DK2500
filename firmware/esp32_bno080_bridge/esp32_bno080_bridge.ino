/*
  VisionGuard ESP32-BNO080 USB Serial Bridge

  Default wiring:
    BNO080 VCC/VIN/3V3 -> ESP32 3V3
    BNO080 GND         -> ESP32 GND
    BNO080 SDA         -> ESP32 GPIO21
    BNO080 SCL         -> ESP32 GPIO22

  Serial baud: 115200
  I2C addresses: 0x4A / 0x4B

  The sketch works as an I2C scanner by default. To enable Adafruit BNO08x
  orientation output, install the Adafruit_BNO08x library and set
  USE_ADAFRUIT_BNO08X to 1.
*/

#include <Arduino.h>
#include <Wire.h>

#define VG_FIRMWARE_VERSION "esp32_bno080_bridge_rc3_0.1"
#define SDA_PIN 21
#define SCL_PIN 22
#define SERIAL_BAUD 115200
#define OUTPUT_HZ 50
#define USE_ADAFRUIT_BNO08X 0

#if USE_ADAFRUIT_BNO08X
#include <Adafruit_BNO08x.h>
Adafruit_BNO08x bno08x(-1);
sh2_SensorValue_t sensorValue;
#endif

uint8_t imuAddr = 0;
bool imuFound = false;
bool orientationReady = false;
uint32_t seqNo = 0;
uint32_t lastOutputMs = 0;
float yawZero = 0.0f;
float pitchZero = 0.0f;
float rollZero = 0.0f;
float lastYaw = 0.0f;
float lastPitch = 0.0f;
float lastRoll = 0.0f;
float lastAx = 0.0f;
float lastAy = 0.0f;
float lastAz = 9.8f;

void scanI2C();
void handleSerialCommand();
void printInfo();
void printStatusJson(const char *status);
void printImuJson(float yaw, float pitch, float roll, float ax, float ay, float az, const char *status);

void setup() {
  Serial.begin(SERIAL_BAUD);
  delay(500);
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);
  scanI2C();
#if USE_ADAFRUIT_BNO08X
  if (imuFound) {
    if (bno08x.begin_I2C(imuAddr, &Wire)) {
      orientationReady = true;
      bno08x.enableReport(SH2_ROTATION_VECTOR, 1000000 / OUTPUT_HZ);
      bno08x.enableReport(SH2_ACCELEROMETER, 1000000 / OUTPUT_HZ);
    } else {
      orientationReady = false;
      printStatusJson("BNO080_FOUND_LIBRARY_NOT_READY");
    }
  }
#else
  if (imuFound) {
    printStatusJson("BNO080_FOUND_LIBRARY_NOT_READY");
  } else {
    printStatusJson("BNO080_NOT_FOUND");
  }
#endif
}

void loop() {
  handleSerialCommand();
#if USE_ADAFRUIT_BNO08X
  if (orientationReady && bno08x.wasReset()) {
    bno08x.enableReport(SH2_ROTATION_VECTOR, 1000000 / OUTPUT_HZ);
    bno08x.enableReport(SH2_ACCELEROMETER, 1000000 / OUTPUT_HZ);
  }
  if (orientationReady && bno08x.getSensorEvent(&sensorValue)) {
    if (sensorValue.sensorId == SH2_ROTATION_VECTOR) {
      float qw = sensorValue.un.rotationVector.real;
      float qx = sensorValue.un.rotationVector.i;
      float qy = sensorValue.un.rotationVector.j;
      float qz = sensorValue.un.rotationVector.k;
      float ysqr = qy * qy;
      float t0 = +2.0f * (qw * qx + qy * qz);
      float t1 = +1.0f - 2.0f * (qx * qx + ysqr);
      float roll = atan2(t0, t1) * 180.0f / PI;
      float t2 = +2.0f * (qw * qy - qz * qx);
      t2 = t2 > 1.0f ? 1.0f : t2;
      t2 = t2 < -1.0f ? -1.0f : t2;
      float pitch = asin(t2) * 180.0f / PI;
      float t3 = +2.0f * (qw * qz + qx * qy);
      float t4 = +1.0f - 2.0f * (ysqr + qz * qz);
      float yaw = atan2(t3, t4) * 180.0f / PI;
      lastYaw = yaw - yawZero;
      lastPitch = pitch - pitchZero;
      lastRoll = roll - rollZero;
    } else if (sensorValue.sensorId == SH2_ACCELEROMETER) {
      lastAx = sensorValue.un.accelerometer.x;
      lastAy = sensorValue.un.accelerometer.y;
      lastAz = sensorValue.un.accelerometer.z;
    }
  }
#endif

  uint32_t now = millis();
  if (now - lastOutputMs >= (1000 / OUTPUT_HZ)) {
    lastOutputMs = now;
#if USE_ADAFRUIT_BNO08X
    if (orientationReady) {
      printImuJson(lastYaw, lastPitch, lastRoll, lastAx, lastAy, lastAz, "OK");
    } else if (imuFound) {
      printStatusJson("BNO080_FOUND_LIBRARY_NOT_READY");
    } else {
      printStatusJson("BNO080_NOT_FOUND");
    }
#else
    if (imuFound) {
      printStatusJson("BNO080_FOUND_LIBRARY_NOT_READY");
    } else {
      printStatusJson("BNO080_NOT_FOUND");
    }
#endif
  }
}

void scanI2C() {
  imuFound = false;
  imuAddr = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    uint8_t err = Wire.endTransmission();
    if (err == 0 && (addr == 0x4A || addr == 0x4B)) {
      imuFound = true;
      imuAddr = addr;
      Serial.print("IMU_STATUS,FOUND,addr=0x");
      Serial.println(addr, HEX);
      return;
    }
  }
  Serial.println("IMU_STATUS,NOT_FOUND");
}

void handleSerialCommand() {
  if (!Serial.available()) return;
  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  cmd.toUpperCase();
  if (cmd == "PING") {
    Serial.println("PONG,ESP32_BNO080_BRIDGE");
  } else if (cmd == "INFO") {
    printInfo();
  } else if (cmd == "ZERO") {
    yawZero += lastYaw;
    pitchZero += lastPitch;
    rollZero += lastRoll;
    Serial.println("ZERO,OK");
  } else if (cmd == "SCAN") {
    scanI2C();
  }
}

void printInfo() {
  Serial.print("INFO,firmware_version=");
  Serial.print(VG_FIRMWARE_VERSION);
  Serial.print(",sda_pin=");
  Serial.print(SDA_PIN);
  Serial.print(",scl_pin=");
  Serial.print(SCL_PIN);
  Serial.print(",imu_addr=");
  if (imuFound) {
    Serial.print("0x");
    Serial.print(imuAddr, HEX);
  } else {
    Serial.print("none");
  }
  Serial.print(",imu_status=");
  Serial.println(orientationReady ? "OK" : (imuFound ? "FOUND_NO_ORIENTATION" : "NOT_FOUND"));
}

void printStatusJson(const char *status) {
  Serial.print("{\"type\":\"imu_status\",\"status\":\"");
  Serial.print(status);
  Serial.print("\",\"addr\":\"");
  if (imuFound) {
    Serial.print("0x");
    Serial.print(imuAddr, HEX);
  }
  Serial.println("\"}");
}

void printImuJson(float yaw, float pitch, float roll, float ax, float ay, float az, const char *status) {
  seqNo++;
  Serial.print("{\"type\":\"imu\",\"seq\":");
  Serial.print(seqNo);
  Serial.print(",\"t_ms\":");
  Serial.print(millis());
  Serial.print(",\"yaw_deg\":");
  Serial.print(yaw, 3);
  Serial.print(",\"pitch_deg\":");
  Serial.print(pitch, 3);
  Serial.print(",\"roll_deg\":");
  Serial.print(roll, 3);
  Serial.print(",\"ax_mps2\":");
  Serial.print(ax, 4);
  Serial.print(",\"ay_mps2\":");
  Serial.print(ay, 4);
  Serial.print(",\"az_mps2\":");
  Serial.print(az, 4);
  Serial.print(",\"status\":\"");
  Serial.print(status);
  Serial.println("\"}");
}
