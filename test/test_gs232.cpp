// Host tests for firmware/gs232_rotator/gs232.h, and a PC stand-in for the board.
//
//   g++ -std=c++11 -Wall -Wextra -I../firmware/gs232_rotator test_gs232.cpp -o test_gs232
//   ./test_gs232            run the checks
//   ./test_gs232 --serve    act as the rotator on stdin/stdout, stepping in real time
//                           (socat links it to a pty, so hamlib's rotctl can drive it)
#include <stdio.h>
#include <string.h>
#include <string>
#include <chrono>
#include <thread>
#include <unistd.h>
#include <fcntl.h>
// Arduino.h defines these as macros; define them here too, so a clash shows up on the PC
// (the first hardware build failed on a helper called degrees()).
#define degrees(rad) ((rad) * 57.295779513082320876798)
#define radians(deg) ((deg) * 0.017453292519943295769)
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
#define abs(x) ((x) > 0 ? (x) : -(x))
#define constrain(amt, low, high) ((amt) < (low) ? (low) : ((amt) > (high) ? (high) : (amt)))
#include "gs232.h"

static std::string got;
static void cap(const char *t) { got += t; }
static int fails = 0;
#define CHECK(c, msg) do { if (c) printf("ok:   %s\n", msg); else { printf("FAIL: %s (got '%s')\n", msg, esc(got).c_str()); fails++; } } while (0)

static std::string esc(const std::string &s) {
  std::string o;
  for (char c : s) o += c == '\r' ? std::string("<CR>") : c == '\n' ? std::string("<LF>") : std::string(1, c);
  return o;
}

static std::string send(Gs232 &g, const char *line) {
  got.clear();
  for (const char *p = line; *p; p++) g.feed(*p);
  return got;
}

static void run(Gs232 &g, int maxSteps = 100000) {      // step until it stops
  for (int i = 0; i < maxSteps && g.moving(); i++) g.stepped(g.nextStep());
}

static int serve() {
  static Gs232 g(4076, [](const char *t) { fputs(t, stdout); fflush(stdout); });
  fcntl(0, F_SETFL, fcntl(0, F_GETFL) | O_NONBLOCK);
  auto last = std::chrono::steady_clock::now();
  for (;;) {
    char c;
    ssize_t r;
    while ((r = read(0, &c, 1)) == 1) g.feed(c);
    if (r == 0) return 0;                                 // stdin closed
    auto now = std::chrono::steady_clock::now();
    if (std::chrono::duration_cast<std::chrono::microseconds>(now - last).count() >= (long)g.stepIntervalUs()) {
      last = now;
      int d = g.nextStep();
      if (d) g.stepped(d);
    }
    std::this_thread::sleep_for(std::chrono::microseconds(200));
  }
}

int main(int argc, char **argv) {
  if (argc > 1 && !strcmp(argv[1], "--serve")) return serve();
  Gs232 g(4076, cap);

  CHECK(send(g, "C2\r") == "AZ=000  EL=000\r\n", "C2 at power-up: AZ=000  EL=000");
  CHECK(send(g, "C\r") == "AZ=000\r\n", "C: AZ=000");
  CHECK(send(g, "B\r") == "EL=000\r\n", "B: EL=000 (no elevation)");
  CHECK(send(g, "M180\r") == "\r", "M180 answers a bare CR");
  CHECK(g.moving() && g.nextStep() == 1, "M180 turns clockwise");
  run(g);
  CHECK(send(g, "C2\r") == "AZ=180  EL=000\r\n", "arrives at 180");
  CHECK(g.position() == 2038, "180 degrees = 2038 half-steps of 4076");

  // hamlib's set_position: "W%03u %03u" + CR, then a second CR
  CHECK(send(g, "W045 000\r\r") == "\r", "hamlib's W045 000 + extra CR: one CR back");
  CHECK(g.nextStep() == -1, "180 -> 45 turns counter-clockwise");
  run(g);
  CHECK(g.azimuth() == 45, "arrives at 45");

  // never through the stop: 350 -> 10 goes back round through 180
  send(g, "M350\r"); run(g);
  send(g, "M010\r");
  CHECK(g.nextStep() == -1, "350 -> 10 goes the long way (counter-clockwise, not through north)");
  run(g);
  CHECK(g.azimuth() == 10, "arrives at 10");

  // R / L / A / S
  send(g, "R\r");
  for (int i = 0; i < 500; i++) g.stepped(g.nextStep());
  CHECK(g.moving() && g.azimuth() > 10, "R turns clockwise");
  CHECK(send(g, "A\r") == "\r" && !g.moving(), "A stops it where it is");
  send(g, "R\r"); run(g);
  CHECK(g.azimuth() == 360, "R on its own stops at the clockwise end (360)");
  send(g, "L\r"); for (int i = 0; i < 100; i++) g.stepped(g.nextStep());
  send(g, "S\r");
  CHECK(!g.moving(), "S stops everything");

  // limits, speeds, 450 mode
  CHECK(send(g, "M400\r") == "?>\r\n", "M400 in 360 mode: ?>");
  CHECK(send(g, "P45\r") == "\r" && send(g, "M400\r") == "\r", "P45, then M400 is allowed");
  run(g);
  CHECK(g.azimuth() == 400, "arrives at 400 (40 degrees past north, the overlap)");
  send(g, "P36\r"); run(g);
  CHECK(g.azimuth() == 360, "back to P36: it comes back inside 360");
  CHECK(send(g, "X1\r") == "\r" && g.stepIntervalUs() == 1000000UL / 150, "X1: slowest");
  CHECK(send(g, "X4\r") == "\r" && g.stepIntervalUs() == 1000000UL / 800, "X4: fastest");
  CHECK(send(g, "X5\r") == "?>\r\n", "X5: ?>");

  // odds and ends
  CHECK(send(g, "c2\n") == "AZ=360  EL=000\r\n", "lower case and LF line ends work too");
  CHECK(send(g, "Q\r") == "?>\r\n" && send(g, "M1234\r") == "?>\r\n" && send(g, "Mabc\r") == "?>\r\n",
        "unknown or malformed commands: ?>");
  CHECK(send(g, "\r\r\n") == "", "empty lines: no reply");
  CHECK(send(g, "E\r") == "\r" && send(g, "U\r") == "\r", "elevation commands acknowledged");
  send(g, "O\r");
  CHECK(g.azimuth() == 0 && !g.moving(), "O: here is now 0");

  printf(fails ? "\n%d FAILED\n" : "\nall passed\n", fails);
  return fails ? 1 : 0;
}
