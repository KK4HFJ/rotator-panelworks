# Antenna rotator controller with a compass dial (GS-232B) + PanelWorks

A desktop panel for an **antenna rotator with a Yaesu GS-232B computer interface**, built with
[PanelWorks](https://github.com/KK4HFJ/panelworks), the Visual Basic-style form builder for Python.

- **Click the compass to turn the antenna there.** Drag first to see the bearing under the mouse.
- The needle shows where the rotator **says** it's pointing, read twice a second. The gold marker
  shows where it's heading.
- CCW / STOP / CW buttons and a speed slider (X1–X4).
- **Point at a grid square:** type your Maidenhead locator and the DX station's, and it works out
  the great-circle bearing and distance (short or long path) and turns there.
- It never turns through the end stop, just like the real rotator, so the coax doesn't wind up.
- 450-degree rotators use their overlap to take the shorter way, and south-stop rotators show true bearings.

**Step-by-step tutorial:** [Antenna Rotator Controller With a Click-to-Turn Compass on Instructables](https://www.instructables.com/Antenna-Rotator-Controller-With-a-Click-to-Turn-Co/)

![The panel running](images/panel-running.png)

There's no rotator on my desk, so the repo also has:

- **`rotator_sim.py`**: a pretend GS-232B rotator. It turns at about 6 degrees a second, like a Yaesu G-450.
- **`firmware/gs232_rotator`**: an Arduino sketch that turns an **ESP32, Uno, Nano or Mega** plus a
  **28BYJ-48 stepper on a ULN2003 board** into a GS-232B-compatible model rotator. Glue a pointer on
  the shaft over a printed compass card. Because it speaks GS-232B, hamlib's `rotctl`/`rotctld`
  (model 603 or 611) and programs built on them can drive it too, not just this panel.

## What's here

| File | What it is |
|---|---|
| `Rotator.json` | The form: controls and their properties (open it in the PanelWorks designer) |
| `Rotator.py` | The event procedures: the GS-232B link, the compass, buttons, grid-square bearings |
| `rotator_sim.py` | A pretend GS-232B rotator on `socket://127.0.0.1:2323` |
| `firmware/gs232_bridge/` | Puts a real GS-232B on Wi-Fi: an ESP32 and a MAX3232 board pass its RS-232 through to TCP port 2323 |
| `firmware/gs232_rotator/` | The model rotator sketch (`gs232_rotator.ino`) and its GS-232B core (`gs232.h`) |
| `test/test_gs232.cpp` | Tests for `gs232.h` on a PC, and a stand-in board for hamlib |
| `test/panel_test.py` | Drives the panel against the simulator through PanelWorks' MCP server (`--modes`: a south-stop, 450-degree rotator) |
| `hardware/compass-card.pdf` | A printable compass card and pointer for the model rotator (US Letter or A4, print at 100%) |
| `images/` | Screenshots and diagrams |

## Quick start

You need Python 3.10+ with Tkinter (the python.org installer has it; on Linux `sudo apt install python3-tk`).

```bash
python -m venv pw
pw/bin/python -m pip install "panelworks[all]"      # Windows: pw\Scripts\python -m pip ...
git clone https://github.com/KK4HFJ/rotator-panelworks.git
cd rotator-panelworks
```

**Without a rotator**, start the simulator in one window and the panel in another:

```bash
python rotator_sim.py
../pw/bin/python -m panelworks Rotator.json --mcp none
```

**With a rotator** (a GS-232B box, or the model rotator sketch), set its serial port first:

```bash
export ROTATOR_PORT=/dev/ttyUSB0                     # Windows: setx ROTATOR_PORT COM5 (new window after)
export MY_GRID=EM66                                  # your grid square (optional; FN31 otherwise)
../pw/bin/python -m panelworks Rotator.json --mcp none
```

To change the panel, open it in the designer: `python -m panelworks Rotator.json --design`.

### Settings

| Variable | Default | What it's for |
|---|---|---|
| `ROTATOR_PORT` | `socket://127.0.0.1:2323` (the simulator) | `COM5`, `/dev/ttyUSB0`, or `socket://rotator.local:2323` for the Wi-Fi bridge |
| `MY_GRID` | `FN31` | your Maidenhead grid square |
| `ROTATOR_RANGE` | 360, sends nothing | `450` for a 450-degree rotator (DXA/DXC series, G-5500): uses the overlap and sends `P45`. `360` sends `P36`. |
| `ROTATOR_STOP` | `N` | `S` if the end stop is at south. The GS-232B counts from the stop, so the panel adds 180. |

## Connecting a real GS-232B

![Two ways to connect a GS-232B](images/gs232b-connect.png)

The GS-232B plugs into the rotator controller's **EXT CONTROL** socket with its 5-pin cable, runs on
12 V DC (70 mA), and has a **DB-9 male RS-232C** port: 9600 baud, 8N1, pin 2 TxD, 3 RxD, 5 ground,
7 RTS, 8 CTS.

- **USB (no ESP32 needed):** a USB-to-RS-232 adapter plus a **straight-through** DB-9 female-to-female
  cable (not null-modem), and PanelWorks talks to the GS-232B directly. On Linux or a Pi, add
  yourself to the `dialout` group.
- **Wi-Fi:** `firmware/gs232_bridge` on an ESP32 with a MAX3232 board, wired as above. Copy
  `secrets.example.h` to `secrets.h` with your Wi-Fi details, upload, and set
  `ROTATOR_PORT=socket://rotator.local:2323` (or the IP it prints on USB).
- **From far away:** use a VPN such as Tailscale between the shack and your laptop or phone, and run
  the panel in the shack with `--web --pin 4321` (or point a remote panel at the bridge). Never
  forward port 2323 to the internet: GS-232B has no password.
- **RS-232 swings ±6 to ±12 V.** Never wire it straight to an ESP32 or Raspberry Pi pin. Check first:
  with the GS-232B on, pin 2 idles at about −6 to −12 V against pin 5; that's the one for R1IN.
- **Baud rate:** the GS-232B sets it from the first carriage returns it receives within 15 s of
  power-up. Start the panel, then switch the GS-232B on.
- **Calibrate once** from a terminal (9600, CR line ends): rotator fully CCW, send `O` then `Y`;
  fully CW, send `F`, adjust the controller's OUT VOL ADJ until it reads the full turn (450 on a
  DXA/DXC), then Enter. The GS-232B manual has the page for each rotator.

![The panel set for a south-stop, 450-degree rotator](images/panel-south-450.png)

Not tested yet: a real GS-232B (this section follows Yaesu's manual and hamlib's driver), and the
bridge sketch on hardware (it's syntax-checked only).

## The GS-232B protocol in one table

9600 baud, 8N1. Every command ends with a carriage return (CR). Replies with data end CR LF;
the others are a single CR.

| Send | Meaning | Reply |
|---|---|---|
| `C2` | where are you pointing? | `AZ=123  EL=000` |
| `C` | azimuth only | `AZ=123` |
| `M123` | turn to 123 degrees (always 3 digits) | CR |
| `W123 045` | turn to 123 degrees, elevation 45 (hamlib uses this) | CR |
| `R` / `L` | turn clockwise / counter-clockwise until stopped | CR |
| `A` / `S` | stop azimuth / stop everything | CR |
| `X1`…`X4` | speed, slowest to fastest | CR |
| anything else | | `?>` |

The replies follow hamlib's GS-232B driver (`AZ=aaa  EL=eee`). The older GS-232A answered `+0aaa+0eee`.

## The model rotator

![Wiring](images/wiring.png)

1. Wire the ULN2003 board as in the diagram:
   - Classic ESP32: IN1–IN4 on GPIO 13, 14, 27, 33.
   - ESP32-S3: GPIO 4, 5, 6, 7.
   - Uno/Nano/Mega: D8–D11.
   - Power: + to 5 V (the classic ESP32's VIN, or the Uno's 5V). An ESP32-S3 DevKit's 5V pin is an input, so feed the ULN2003 from a separate 5 V supply, with the grounds joined.
2. Open `firmware/gs232_rotator/gs232_rotator.ino` in the Arduino IDE (keep `gs232.h` beside it), pick your board, and upload.
3. Screw or tape the motor down, and fix the compass card to the same base. A loose motor twists on long moves (5 degrees after a full turn in testing); fixed down, it repeats within about 1 degree of gear backlash.
4. Turn the pointer to north by hand. That's the counter-clockwise stop: 0 degrees.
5. Set `ROTATOR_PORT` to the board's port and run the panel.

![The breadboard: classic ESP32 DevKit and ULN2003](images/breadboard.jpg)

![The pointer sent to 0, 90, 180 and 270 degrees, motor screwed down](images/pointer-headings.jpg)

The position is saved to EEPROM a couple of seconds after each move, so it survives a power cycle. If it ever gets out of step, point it north and send `O` (in this sketch that means "here is 0").

The 28BYJ-48's gearbox is about 63.68:1, which gives **4076 half-steps** per turn of the shaft. Some batches are exactly 64:1 (4096). If a full turn comes up short or long, change `STEPS_PER_REV`.

**With hamlib:** `rotctl -m 603 -r /dev/ttyUSB0 -s 9600`, then `P 120 0` turns to 120 and `p` reads the position. `rotctld` with the same options serves it to any program that talks to rotctld.

## Testing

```bash
cd test
g++ -std=c++11 -Wall -Wextra -I../firmware/gs232_rotator test_gs232.cpp -o test_gs232 && ./test_gs232
```

- 28 checks of the GS-232B core: replies, hamlib's `W` with its extra CR, the end stop (350 → 10 goes
  the long way), R/L/A/S, 360 and 450 modes, speeds, bad commands.
- `./test_gs232 --serve` runs the same core as a stand-in board. Linked to a pty with socat, it was driven by
  **hamlib 4.5.5's `rotctl`** with models 603 and 611: `P 120 0`, `p` → `120`, stop mid-turn.
  The simulator passes the same rotctl checks.
- `test/panel_test.py` runs the panel against the simulator. It checks:
  - clicking the compass;
  - typing a bearing;
  - CCW then STOP;
  - the speed slider;
  - FN31 → JO01 (52 degrees, 5,524 km) and the long path (232 degrees);
  - that a bad grid square is refused.
  All 13 checks pass, and `--modes` adds 7 more for a south-stop, 450-degree rotator (all pass).

**On hardware (1 Dec 2026)**, on a classic ESP32 with a ULN2003 and 28BYJ-48 (Arduino core 3.3.12): it builds clean (21 % flash, 6 % RAM), and every step passes:
- `M090` turns clockwise and reaches 90 in about 1.3 s.
- 350 → 10 goes the long way round.
- `X1` slows it, `S` stops it, `Q` gets `?>`.
- The panel drives it.
- Six full turns land back on the mark, so 4076 half-steps per turn is right for that batch.
- The position survives a USB unplug.
- hamlib 4.7.2 `rotctl` works with models 603 and 611 on Windows.

The first hardware build caught two things, both fixed:
- a helper called `degrees()` clashed with Arduino's `degrees` macro (the host test now defines Arduino's macros, so a clash shows up on the PC too);
- the step order turned the shaft counter-clockwise.

![The panel driving the ESP32 model rotator on COM7](images/panel-com7.png)

Not tested: the Uno/Mega build on a real board, and the panel against a real Yaesu GS-232B.

## License

MIT. Steve Spence, KK4HFJ.
