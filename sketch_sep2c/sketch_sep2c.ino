#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

Adafruit_PWMServoDriver pwm(0x40);

const uint8_t NUM_SERVOS = 9;
const uint8_t CHANNELS[NUM_SERVOS] = {0,1,2,3,4,5,6,7,8};  // PCA9685 channels

// Per-servo pulse limits (µs). Adjust if a servo needs a different range.
uint16_t US_MIN[NUM_SERVOS] = {600,600,600,600,600,600,600,600,600};
uint16_t US_MAX[NUM_SERVOS] = {2400,2400,2400,2400,2400,2400,2400,2400,2400};

const float SERVO_FREQ = 50.0; // Hz

static inline uint16_t usToCount(uint16_t us) {
  // count = us * (4096 * freq / 1e6)
  float counts = (us * 4096.0f * SERVO_FREQ) / 1000000.0f;
  if (counts < 0) counts = 0;
  if (counts > 4095) counts = 4095;
  return (uint16_t)(counts + 0.5f);
}

static inline float mapf(float x, float in_min, float in_max, float out_min, float out_max) {
  return (x - in_min) * (out_max - out_min) / (in_max - in_min) + out_min;
}

void setAngle(uint8_t idx, int angle) {
  if (idx >= NUM_SERVOS) return;
  angle = constrain(angle, 0, 180);
  float usf = mapf((float)angle, 0.0f, 180.0f, (float)US_MIN[idx], (float)US_MAX[idx]);
  uint16_t pulse = usToCount((uint16_t)(usf + 0.5f));
  pwm.setPWM(CHANNELS[idx], 0, pulse);
}

bool parseNineAngles(const String& line, int outAngles[NUM_SERVOS]) {
  String s = line;
  s.replace(',', ' ');
  uint8_t got = 0;
  int start = 0;

  while (got < NUM_SERVOS) {
    // skip leading spaces
    while (start < (int)s.length() && isspace(s[start])) start++;
    if (start >= (int)s.length()) break;

    // find token end
    int end = start;
    while (end < (int)s.length() && !isspace(s[end])) end++;
    String tok = s.substring(start, end);
    outAngles[got] = constrain(tok.toInt(), 0, 180);
    got++;
    start = end;
  }

  return (got == NUM_SERVOS);
}

void setup() {
  Serial.begin(115200);
  Wire.begin();
  pwm.begin();
  pwm.setPWMFreq(SERVO_FREQ);
  delay(20);

  // Initialize all to 90°
  for (uint8_t i = 0; i < NUM_SERVOS; i++) setAngle(i, 90);
  Serial.println("READY");
}

void loop() {
  static String buf;
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\r') continue;
    if (c == '\n') {
      buf.trim();
      if (buf.length() > 0) {
        int angles[NUM_SERVOS];
        if (parseNineAngles(buf, angles)) {
          for (uint8_t i = 0; i < NUM_SERVOS; i++) setAngle(i, angles[i]);
          Serial.println("OK");
        } else {
          Serial.println("ERR Need 9 angles (0-180)");
        }
      }
      buf = "";
    } else {
      buf += c;
      if (buf.length() > 120) buf = ""; // safety reset on absurdly long line
    }
  }
}
