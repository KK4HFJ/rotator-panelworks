// gs232.h: a Yaesu GS-232B-compatible rotator controller, in plain C++ so the same code runs
// on an Arduino Uno/Mega, an ESP32, and on a PC for testing (test/test_gs232.cpp).
//
// It answers the commands hamlib's "GS-232B" models (rotctl -m 603 / 611) and most logging
// and tracking programs send, and turns a stepper to the requested azimuth:
//
//   C          report azimuth             -> AZ=123<CR><LF>
//   C2         report azimuth, elevation  -> AZ=123  EL=000<CR><LF>   (no elevation: 000)
//   B          report elevation           -> EL=000<CR><LF>
//   Maaa       turn to aaa degrees        -> <CR>
//   Waaa eee   turn to aaa (eee ignored)  -> <CR>
//   R / L      turn clockwise / counter-clockwise until told to stop (or the end stop)
//   A / S      stop azimuth / stop everything;  E, U, D: no elevation here, just acknowledged
//   X1..X4     speed, slowest to fastest
//   P36 / P45  360 or 450 degree rotation (450 = an extra 90 degrees past north)
//   O          calibrate: "the antenna is pointing at 0 now" (this sketch's meaning; on a
//              real GS-232 O starts its pot calibration)
//   anything else                         -> ?><CR><LF>
//
// Commands end with a carriage return (a line feed works too). Angles are whole degrees from
// the counter-clockwise end stop, which is north on a north-centred rotator. Like a real
// rotator it never turns through the stop: 350 -> 10 goes the long way round, which is what
// keeps the coax from winding up.
#pragma once
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <ctype.h>

class Gs232 {
 public:
  typedef void (*Writer)(const char *text);

  // stepsPerRev: steps for 360 degrees of the antenna (28BYJ-48 half-stepping: about 4076)
  Gs232(long stepsPerRev, Writer out) : spr_(stepsPerRev), out_(out) {}

  // Feed every received character.
  void feed(char c) {
    if (c == '\r' || c == '\n') {
      buf_[n_] = 0;
      if (n_) command(buf_);           // empty lines (hamlib sends an extra CR) are ignored
      n_ = 0;
      return;
    }
    if (n_ < (int)sizeof buf_ - 1) buf_[n_++] = (char)toupper((unsigned char)c);
  }

  // Microseconds between steps at the current speed.
  unsigned long stepIntervalUs() const { return 1000000UL / kRate[speed_ - 1]; }

  // Which way to step now: +1 clockwise, -1 counter-clockwise, 0 = stay. Call it once per
  // stepIntervalUs(); after taking the step, call stepped(dir).
  int nextStep() const {
    if (target_ > pos_) return 1;
    if (target_ < pos_) return -1;
    return 0;
  }
  void stepped(int dir) { pos_ += dir; }

  bool moving() const { return target_ != pos_; }
  int azimuth() const { return (int)((pos_ * 360 + spr_ / 2) / spr_); }   // rounded degrees
  long position() const { return pos_; }
  void setPosition(long steps) { pos_ = target_ = steps; }              // e.g. from EEPROM
  int maxAzimuth() const { return maxAz_; }
  int speed() const { return speed_; }

 private:
  static const unsigned int kRate[4];    // steps per second for X1..X4

  long spr_;
  Writer out_;
  char buf_[24];
  int n_ = 0;
  long pos_ = 0, target_ = 0;
  int maxAz_ = 360;
  int speed_ = 4;

  long stepsFor(long deg) const { return (deg * spr_ + 180) / 360; }

  // "123" -> 123; false unless it's 1-3 digits and nothing else
  // (not "degrees": Arduino.h defines degrees() as a macro)
  static bool parseDegrees(const char *s, long *v) {
    int n = 0;
    while (s[n] >= '0' && s[n] <= '9') n++;
    if (n == 0 || n > 3) return false;
    *v = atol(s);
    return s[n] == 0 || s[n] == ' ';
  }

  void reply(const char *text) { if (out_) out_(text); }

  void report(bool az, bool el) {
    char line[32];
    if (az && el) snprintf(line, sizeof line, "AZ=%03d  EL=000\r\n", azimuth());
    else if (az) snprintf(line, sizeof line, "AZ=%03d\r\n", azimuth());
    else snprintf(line, sizeof line, "EL=000\r\n");
    reply(line);
  }

  void command(const char *c) {
    long a;
    if (!strcmp(c, "C")) { report(true, false); return; }
    if (!strcmp(c, "C2")) { report(true, true); return; }
    if (!strcmp(c, "B")) { report(false, true); return; }
    if ((c[0] == 'M' || c[0] == 'W') && parseDegrees(c + 1, &a) && a <= maxAz_) {
      target_ = stepsFor(a);             // W's elevation (after the space) is ignored
      reply("\r");
      return;
    }
    if (!strcmp(c, "R")) { target_ = stepsFor(maxAz_); reply("\r"); return; }
    if (!strcmp(c, "L")) { target_ = 0; reply("\r"); return; }
    if (!strcmp(c, "A") || !strcmp(c, "S")) { target_ = pos_; reply("\r"); return; }
    if (!strcmp(c, "E") || !strcmp(c, "U") || !strcmp(c, "D")) { reply("\r"); return; }
    if (c[0] == 'X' && c[1] >= '1' && c[1] <= '4' && !c[2]) { speed_ = c[1] - '0'; reply("\r"); return; }
    if (!strcmp(c, "P36")) { maxAz_ = 360; if (target_ > stepsFor(360)) target_ = stepsFor(360); reply("\r"); return; }
    if (!strcmp(c, "P45")) { maxAz_ = 450; reply("\r"); return; }
    if (!strcmp(c, "O")) { pos_ = target_ = 0; reply("\r"); return; }
    reply("?>\r\n");
  }
};

// X1..X4. A 28BYJ-48 tops out around 800 half-steps a second (about 70 degrees a second
// of the shaft); a real rotator is far slower, about 6 degrees a second.
const unsigned int Gs232::kRate[4] = {150, 300, 500, 800};
