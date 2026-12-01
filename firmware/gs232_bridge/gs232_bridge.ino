// gs232_bridge: put a real Yaesu GS-232B on Wi-Fi with an ESP32 and a MAX3232 board.
//
// The GS-232B speaks RS-232 (+/-6 V or more). The ESP32 speaks 3.3 V. A MAX3232 board sits
// between them, and this sketch passes every byte both ways between the GS-232B and:
//   - a TCP client on port 2323 (the PanelWorks panel: ROTATOR_PORT=socket://rotator.local:2323), and
//   - the USB serial port, so it also works as a plain USB-to-RS-232 adapter at 9600 baud
//     (hamlib's rotctl, or the panel with ROTATOR_PORT=COMx).
// It doesn't interpret anything: the GS-232B does all the work.
//
// Wiring (MAX3232 board powered from the ESP32's 3V3 and GND):
//   ESP32 TX2 (GPIO 17)  -> MAX3232 T1IN      T1OUT -> GS-232B DB-9 pin 3 (its RxD)
//   ESP32 RX2 (GPIO 16)  <- MAX3232 R1OUT     R1IN  <- GS-232B DB-9 pin 2 (its TxD)
//   ESP32 GPIO 4 (held low) -> MAX3232 T2IN   T2OUT -> GS-232B DB-9 pin 7 (RTS: "go ahead")
//   GND -> MAX3232 GND -> GS-232B DB-9 pin 5
// Check before connecting: with the GS-232B on, its pin 2 idles at about -6 to -12 V
// against pin 5. That's the pin to wire to R1IN. Never connect it to an ESP32 pin directly.
//
// ESP32-S3: use RX 18, TX 17 and RTS 4 (set below). Copy secrets.example.h to secrets.h and
// put your Wi-Fi name and password in it (secrets.h is not committed).
//
// The GS-232B picks its baud rate from the first few carriage returns it gets after
// power-up (within 15 s); the panel's twice-a-second "C2" does that for you.
#include <WiFi.h>
#include <ESPmDNS.h>
#include "secrets.h"            // #define WIFI_SSID "..." and #define WIFI_PASS "..."

#if defined(CONFIG_IDF_TARGET_ESP32S3)
const int RX_PIN = 18, TX_PIN = 17, RTS_PIN = 4;
#else
const int RX_PIN = 16, TX_PIN = 17, RTS_PIN = 4;
#endif
const long BAUD = 9600;
const uint16_t TCP_PORT = 2323;
const char *HOSTNAME = "rotator";   // rotator.local

WiFiServer server(TCP_PORT);
WiFiClient client;

void setup() {
  Serial.begin(BAUD);
  Serial2.begin(BAUD, SERIAL_8N1, RX_PIN, TX_PIN);
  pinMode(RTS_PIN, OUTPUT);
  digitalWrite(RTS_PIN, LOW);       // the MAX3232 inverts: low here = RTS asserted at the DB-9

  WiFi.mode(WIFI_STA);
  WiFi.setHostname(HOSTNAME);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  unsigned long t0 = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - t0 < 20000) delay(250);
  if (WiFi.status() == WL_CONNECTED) {
    MDNS.begin(HOSTNAME);
    server.begin();
    server.setNoDelay(true);
    Serial.print("\r\ngs232_bridge: socket://");
    Serial.print(WiFi.localIP().toString().c_str());
    Serial.print(":2323 (or rotator.local)\r\n");
  } else {
    Serial.print("\r\ngs232_bridge: no Wi-Fi, USB only\r\n");
  }
}

void loop() {
  // a new panel connection replaces the old one (only one program should drive the rotator)
  if (server.hasClient()) {
    if (client) client.stop();
    client = server.accept();
  }

  uint8_t buf[64];
  // GS-232B -> panel (and USB)
  int n = Serial2.available();
  if (n > 0) {
    n = Serial2.readBytes(buf, n > (int)sizeof buf ? sizeof buf : n);
    if (client && client.connected()) client.write(buf, n);
    Serial.write(buf, n);
  }
  // panel -> GS-232B
  if (client && client.connected()) {
    n = client.available();
    if (n > 0) {
      n = client.read(buf, n > (int)sizeof buf ? sizeof buf : n);
      if (n > 0) Serial2.write(buf, n);
    }
  }
  // USB -> GS-232B
  n = Serial.available();
  if (n > 0) {
    n = Serial.readBytes(buf, n > (int)sizeof buf ? sizeof buf : n);
    Serial2.write(buf, n);
  }

  // Wi-Fi dropped? Try again every 10 s.
  static unsigned long lastTry = 0;
  if (WiFi.status() != WL_CONNECTED && millis() - lastTry > 10000) {
    lastTry = millis();
    WiFi.reconnect();
  }
}
