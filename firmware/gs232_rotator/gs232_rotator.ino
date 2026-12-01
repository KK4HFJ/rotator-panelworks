// gs232_rotator: a model antenna rotator that speaks Yaesu GS-232B over USB serial.
// A 28BYJ-48 stepper on a ULN2003 board turns a pointer (or a small antenna); the PanelWorks
// panel, hamlib's rotctl/rotctld (model 603 or 611) and most logging and satellite-tracking
// programs can drive it, because they all speak GS-232B.
//
// Boards: Arduino Uno, Nano or Mega, or any ESP32. Pick the pins below. 9600 baud, 8N1.
//
// Wiring (ULN2003 board):
//   IN1-IN4 -> the four pins below.  + -> 5 V,  - -> GND (the same GND as the board).
//   Uno/Nano/Mega: the 5V pin.  Classic ESP32 DevKit: the VIN pin (USB 5 V).
//   (An ESP32-S3 DevKit's 5V pin is an input only: feed the ULN2003 from a separate 5 V.)
//
// Before the first power-up, turn the pointer to north (the counter-clockwise stop) by hand,
// or send O once it's pointing north. The position is saved when it stops, so it survives a
// power cycle, as long as nobody turns it by hand while it's off.
#include <EEPROM.h>
#include "gs232.h"

#if defined(CONFIG_IDF_TARGET_ESP32S3)
const int COIL[4] = {4, 5, 6, 7};            // ESP32-S3 (it has no GPIO 27 or 33 to spare)
#elif defined(ARDUINO_ARCH_ESP32)
const int COIL[4] = {13, 14, 27, 33};        // classic ESP32 (my relay1 board)
#else
const int COIL[4] = {8, 9, 10, 11};          // Uno / Nano / Mega
#endif

// 28BYJ-48: 64 half-steps per motor turn, gearbox about 63.684:1 -> 4076 half-steps per
// output turn. Some batches are exactly 64:1 (4096). If a full turn comes up short or long,
// fix it here.
const long STEPS_PER_REV = 4076;

const uint8_t HALF_STEP[8] = {0x1, 0x3, 0x2, 0x6, 0x4, 0xC, 0x8, 0x9};   // IN1..IN4 bits
const unsigned long COILS_OFF_MS = 300;      // after stopping (the gearbox holds it)
const unsigned long SAVE_AFTER_MS = 2000;    // save the position this long after stopping

void serialWrite(const char *text) { Serial.print(text); }

Gs232 rot(STEPS_PER_REV, serialWrite);
int phase = 0;
bool coilsOn = false;
unsigned long lastStepUs = 0, stoppedAtMs = 0;
long savedPos = -1;

void coils(uint8_t bits) {
  for (int i = 0; i < 4; i++) digitalWrite(COIL[i], (bits >> i) & 1);
}

// ---- saving the position ----------------------------------------------------------------
const uint32_t MAGIC = 0x52543233;            // "RT23": something valid is stored
struct Saved { uint32_t magic; long pos; };

void savePosition() {
  Saved s = {MAGIC, rot.position()};
  EEPROM.put(0, s);
#if defined(ARDUINO_ARCH_ESP32)
  EEPROM.commit();
#endif
  savedPos = rot.position();
}

void loadPosition() {
  Saved s;
  EEPROM.get(0, s);
  if (s.magic == MAGIC && s.pos >= 0 && s.pos <= STEPS_PER_REV * 450L / 360) rot.setPosition(s.pos);
  savedPos = rot.position();
}

void setup() {
  Serial.begin(9600);
#if defined(ARDUINO_ARCH_ESP32)
  EEPROM.begin(sizeof(Saved));
#endif
  for (int i = 0; i < 4; i++) pinMode(COIL[i], OUTPUT);
  coils(0);
  loadPosition();
}

void loop() {
  while (Serial.available()) rot.feed((char)Serial.read());

  unsigned long nowUs = micros();
  if (nowUs - lastStepUs >= rot.stepIntervalUs()) {
    lastStepUs = nowUs;
    int dir = rot.nextStep();
    if (dir) {
      phase = (phase + (dir > 0 ? 7 : 1)) & 7;   // up the azimuth = clockwise, seen from the shaft end
      coils(HALF_STEP[phase]);
      coilsOn = true;
      rot.stepped(dir);
      stoppedAtMs = millis();
    }
  }

  unsigned long idle = millis() - stoppedAtMs;
  if (!rot.moving()) {
    if (coilsOn && idle >= COILS_OFF_MS) { coils(0); coilsOn = false; }
    if (rot.position() != savedPos && idle >= SAVE_AFTER_MS) savePosition();
  }
}
