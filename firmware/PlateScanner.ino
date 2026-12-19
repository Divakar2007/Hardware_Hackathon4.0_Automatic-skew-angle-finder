#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <math.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64

// ================= PIN DEFINITIONS (MATCHING GLYPH C3 LAYOUT) =================
const int OLED_SDA = 4;  // SDA (IO4)
const int OLED_SCL = 5;  // SCL (IO5)

// 3 Ultrasonic Sensors (Shared TRIG on D2)
const int TRIG_SHARED = 2;  // D2  (IO2)  -> Shorted TRIG of US1, US2, US3
const int ECHO_US1    = 3;  // D3  (IO3)  -> X-Axis Side Sensor
const int ECHO_US2    = 18; // A2  (IO18) -> Y-Axis Adjacent Side Sensor
const int ECHO_US3    = 21; // TX  (IO21) -> Top-Down Thickness Sensor

// 2 Keypad Buttons (Keypad Pin 1 goes to GND)
const int BTN_START = 0; // Keypad Pin 5 -> D0 (IO0) : Start Auto X-Y Scan
const int BTN_STOP  = 1; // Keypad Pin 6 -> D1 (IO1) : Emergency Stop & Reset

// TB6612FNG Motor A (X-Axis)
const int PWMA_PIN = 6;  // MO (IO6)
const int AIN1_PIN = 7;  // MI (IO7)
const int AIN2_PIN = 20; // RX (IO20)

// TB6612FNG Motor B (Y-Axis)
const int PWMB_PIN = 10; // SCK (IO10)
const int BIN1_PIN = 19; // A3  (IO19)
const int BIN2_PIN = 9;  // D9  (IO9)

// ================= CALIBRATION & SPEED CONSTANTS =================
const float SPEED_X_MM_PER_SEC = 25.0; // Assumed speed (mm/s) - update later
const float SPEED_Y_MM_PER_SEC = 25.0; // Assumed speed (mm/s) - update later

const float REF_DIST_X_MM    = 200.0; // Empty background distance on X (mm)
const float REF_DIST_Y_MM    = 200.0; // Empty background distance on Y (mm)
const float DETECT_MARGIN_MM = 15.0;  // Plate detected when dist < 185.0 mm
const float TABLE_HEIGHT_MM  = 150.0; // Height of Top US3 above bare table (mm)

// 12V Safety Cap for 6V BO Motors
const int MAX_SAFE_PWM = 125;
const int MOTOR_SPEED  = 115;
const float SOUND_SPEED = 0.343;
const unsigned long MAX_SCAN_TIME_MS = 15000;

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

enum ScanState {
  IDLE,
  X_SEEK_START,
  X_SCAN_PLATE,
  Y_SEEK_START,
  Y_SCAN_PLATE,
  SCAN_COMPLETE
};

ScanState currentState = IDLE;

float x_d1 = 0, x_d2 = 0, x_lastValid = 0;
float y_d1 = 0, y_d2 = 0, y_lastValid = 0;
unsigned long edgeStartTime = 0;
unsigned long axisMoveStartTime = 0;

float finalDimX = 0.0;
float finalDimY = 0.0;
float skewAngleX = 0.0;
float skewAngleY = 0.0;
float maxThickness = 0.0;

float liveX = -1.0;
float liveY = -1.0;
float liveTop = -1.0;
float liveThick = 0.0;

// ================= MOTOR CONTROL HELPERS =================
void stopAllMotors() {
  analogWrite(PWMA_PIN, 0);
  digitalWrite(AIN1_PIN, LOW);
  digitalWrite(AIN2_PIN, LOW);

  analogWrite(PWMB_PIN, 0);
  digitalWrite(BIN1_PIN, LOW);
  digitalWrite(BIN2_PIN, LOW);
}

void runMotorX() {
  stopAllMotors();
  int safePwm = constrain(MOTOR_SPEED, 0, MAX_SAFE_PWM);
  digitalWrite(AIN1_PIN, HIGH);
  digitalWrite(AIN2_PIN, LOW);
  analogWrite(PWMA_PIN, safePwm);
}

void runMotorY() {
  stopAllMotors();
  int safePwm = constrain(MOTOR_SPEED, 0, MAX_SAFE_PWM);
  digitalWrite(BIN1_PIN, HIGH);
  digitalWrite(BIN2_PIN, LOW);
  analogWrite(PWMB_PIN, safePwm);
}

// ================= ULTRASONIC SENSING =================
float readSingleUltrasonicMm(int echoPin) {
  float readings[3];
  for (int i = 0; i < 3; i++) {
    digitalWrite(TRIG_SHARED, LOW);
    delayMicroseconds(2);
    digitalWrite(TRIG_SHARED, HIGH);
    delayMicroseconds(10);
    digitalWrite(TRIG_SHARED, LOW);

    long duration = pulseIn(echoPin, HIGH, 20000);
    readings[i] = (duration == 0) ? -1.0 : (duration * SOUND_SPEED) / 2.0;
    delay(8);
  }

  if (readings[0] > readings[1]) { float t = readings[0]; readings[0] = readings[1]; readings[1] = t; }
  if (readings[1] > readings[2]) { float t = readings[1]; readings[1] = readings[2]; readings[2] = t; }
  if (readings[0] > readings[1]) { float t = readings[0]; readings[0] = readings[1]; readings[1] = t; }
  return readings[1];
}

void pollSensors() {
  liveX   = readSingleUltrasonicMm(ECHO_US1);
  liveY   = readSingleUltrasonicMm(ECHO_US2);
  liveTop = readSingleUltrasonicMm(ECHO_US3);

  if (liveTop > 0 && liveTop <= TABLE_HEIGHT_MM) {
    float raw = TABLE_HEIGHT_MM - liveTop;
    liveThick = (raw < 0.5) ? 0.0 : raw;
    if ((currentState == X_SCAN_PLATE || currentState == Y_SCAN_PLATE) && liveThick > maxThickness) {
      maxThickness = liveThick;
    }
  } else {
    liveThick = 0.0;
  }
}

// ================= OLED DISPLAY =================
void updateOLED() {
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);

  if (currentState == IDLE) {
    display.setCursor(0, 0);
    display.println("2-AXIS PLATE SCANNER");
    display.drawLine(0, 10, 128, 10, SSD1306_WHITE);
    display.setCursor(0, 14);
    display.print("X:"); display.print(liveX, 0);
    display.print(" Y:"); display.print(liveY, 0);
    display.print(" T:"); display.print(liveThick, 1);
    display.setCursor(0, 32);
    display.println("[1]: Start Auto Scan");
    display.setCursor(0, 52);
    display.println("[2]: Stop/Reset");
  }
  else if (currentState == X_SEEK_START || currentState == X_SCAN_PLATE) {
    display.setCursor(0, 0);
    display.println("SCANNING X-PLANE...");
    display.drawLine(0, 10, 128, 10, SSD1306_WHITE);
    display.setCursor(0, 16);
    display.println(currentState == X_SEEK_START ? "Seeking Start Edge..." : "Measuring X Width...");
    display.setCursor(0, 30);
    display.print("US1 (X): "); display.print(liveX, 1); display.println(" mm");
    display.print("d1: "); display.print(x_d1, 1); display.println(" mm");
    display.setCursor(0, 54);
    display.println("Press [2] to Abort");
  }
  else if (currentState == Y_SEEK_START || currentState == Y_SCAN_PLATE) {
    display.setCursor(0, 0);
    display.println("SCANNING Y-PLANE...");
    display.drawLine(0, 10, 128, 10, SSD1306_WHITE);
    display.setCursor(0, 16);
    display.println(currentState == Y_SEEK_START ? "Seeking Start Edge..." : "Measuring Y Length...");
    display.setCursor(0, 30);
    display.print("US2 (Y): "); display.print(liveY, 1); display.println(" mm");
    display.print("X-Dim: "); display.print(finalDimX, 1); display.println(" mm");
    display.setCursor(0, 54);
    display.println("Press [2] to Abort");
  }
  else if (currentState == SCAN_COMPLETE) {
    display.setCursor(0, 0);
    display.println("SCAN RESULTS");
    display.drawLine(0, 9, 128, 9, SSD1306_WHITE);

    display.setCursor(0, 13);
    display.print("Size: ");
    display.print(finalDimX, 1);
    display.print(" x ");
    display.print(finalDimY, 1);
    display.println("mm");

    display.setCursor(0, 25);
    display.print("Skew X: ");
    display.print(skewAngleX, 1);
    display.println(" deg");

    display.setCursor(0, 36);
    display.print("Skew Y: ");
    display.print(skewAngleY, 1);
    display.println(" deg");

    display.setCursor(0, 47);
    display.print("Thick : ");
    display.print(maxThickness, 1);
    display.println(" mm");

    display.setCursor(0, 56);
    display.println("[2]: Reset");
  }

  display.display();
}

bool buttonPressed(int pin) {
  if (digitalRead(pin) == LOW) {
    delay(30);
    if (digitalRead(pin) == LOW) {
      while (digitalRead(pin) == LOW);
      return true;
    }
  }
  return false;
}

void resetSystem() {
  stopAllMotors();
  currentState = IDLE;
  x_d1 = x_d2 = x_lastValid = 0;
  y_d1 = y_d2 = y_lastValid = 0;
  finalDimX = finalDimY = 0;
  skewAngleX = skewAngleY = 0;
  maxThickness = 0;
}

void setup() {
  Serial.begin(115200);

  pinMode(TRIG_SHARED, OUTPUT);
  pinMode(ECHO_US1, INPUT);
  pinMode(ECHO_US2, INPUT);
  pinMode(ECHO_US3, INPUT);

  pinMode(BTN_START, INPUT_PULLUP);
  pinMode(BTN_STOP, INPUT_PULLUP);

  pinMode(PWMA_PIN, OUTPUT);
  pinMode(AIN1_PIN, OUTPUT);
  pinMode(AIN2_PIN, OUTPUT);
  pinMode(PWMB_PIN, OUTPUT);
  pinMode(BIN1_PIN, OUTPUT);
  pinMode(BIN2_PIN, OUTPUT);
  stopAllMotors();

  Wire.begin(OLED_SDA, OLED_SCL);
  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    while (true) { delay(10); }
  }

  display.clearDisplay();
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(0, 24);
  display.println("X-Y Scanner Ready");
  display.display();
  delay(800);
}

void loop() {
  if (buttonPressed(BTN_STOP)) {
    resetSystem();
    updateOLED();
    return;
  }

  pollSensors();

  if (currentState == IDLE && buttonPressed(BTN_START)) {
    resetSystem();
    currentState = X_SEEK_START;
    axisMoveStartTime = millis();
    runMotorX();
  }

  float threshX = REF_DIST_X_MM - DETECT_MARGIN_MM; // 185.0 mm
  float threshY = REF_DIST_Y_MM - DETECT_MARGIN_MM; // 185.0 mm

  switch (currentState) {
    case X_SEEK_START:
      if (liveX > 0 && liveX < threshX) {
        x_d1 = liveX;
        x_lastValid = liveX;
        edgeStartTime = millis();
        currentState = X_SCAN_PLATE;
      } else if (millis() - axisMoveStartTime > MAX_SCAN_TIME_MS) {
        resetSystem();
      }
      break;

    case X_SCAN_PLATE:
      if (liveX > 0 && liveX < threshX) {
        x_lastValid = liveX;
      } else {
        stopAllMotors();
        x_d2 = x_lastValid;
        float travelTimeSec = (millis() - edgeStartTime) / 1000.0;
        float scanLengthX = SPEED_X_MM_PER_SEC * travelTimeSec;
        float diffX = x_d2 - x_d1;

        skewAngleX = atan2(diffX, scanLengthX) * (180.0 / PI);
        finalDimX  = sqrt((scanLengthX * scanLengthX) + (diffX * diffX));

        delay(300);
        currentState = Y_SEEK_START;
        axisMoveStartTime = millis();
        runMotorY();
      }
      break;

    case Y_SEEK_START:
      if (liveY > 0 && liveY < threshY) {
        y_d1 = liveY;
        y_lastValid = liveY;
        edgeStartTime = millis();
        currentState = Y_SCAN_PLATE;
      } else if (millis() - axisMoveStartTime > MAX_SCAN_TIME_MS) {
        resetSystem();
      }
      break;

    case Y_SCAN_PLATE:
      if (liveY > 0 && liveY < threshY) {
        y_lastValid = liveY;
      } else {
        stopAllMotors();
        y_d2 = y_lastValid;
        float travelTimeSec = (millis() - edgeStartTime) / 1000.0;
        float scanLengthY = SPEED_Y_MM_PER_SEC * travelTimeSec;
        float diffY = y_d2 - y_d1;

        skewAngleY = atan2(diffY, scanLengthY) * (180.0 / PI);
        finalDimY  = sqrt((scanLengthY * scanLengthY) + (diffY * diffY));

        currentState = SCAN_COMPLETE;
      }
      break;

    default:
      break;
  }

  updateOLED();
  delay(40);
}
