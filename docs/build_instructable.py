"""The Instructable's text, as HTML per step, plus the images each step gets."""
import json
import re

REPO = "https://github.com/KK4HFJ/rotator-panelworks"
PW = "https://github.com/KK4HFJ/panelworks"
HAMLIB = "https://hamlib.github.io/"
RAW = "https://raw.githubusercontent.com/KK4HFJ/rotator-panelworks/main/images/"

TITLE = "Antenna Rotator Controller With a Click-to-Turn Compass (Yaesu GS-232B) Using PanelWorks"

INTRO = f"""
<p>Turning a beam with the knob on a rotator control box works, but I wanted to <b>click a compass on my PC and have the antenna go there</b>, and to type in a station's grid square and have the panel work out the bearing for me. So I built a rotator panel with <a href="{PW}">PanelWorks</a>, my free Visual Basic-style panel builder for Python.</p>
<p>It talks <b>Yaesu GS-232B</b>, the computer-interface language almost every rotator controller and logging program understands. It shows:</p>
<ul>
<li>A compass you click to turn the antenna; drag first to see the bearing under the mouse</li>
<li>Where the rotator says it's pointing, read twice a second, on a big LED readout and as a needle</li>
<li>CCW / STOP / CW buttons and a speed slider</li>
<li>"Point at a grid square": your Maidenhead locator and theirs in, great-circle bearing and distance out (short or long path), and the antenna turns there</li>
</ul>
<p>No rotator? There's a simulator in the project that turns at about 6 degrees a second, like a Yaesu G-450, so you can try it tonight. And there's an Arduino sketch that turns an <b>ESP32 or an Uno plus a $5 28BYJ-48 stepper</b> into a GS-232B-compatible model rotator, with a pointer on a compass card, that hamlib's rotctl can drive too. Everything is on GitHub: <a href="{REPO}">{REPO}</a></p>
"""

SUPPLIES = f"""
<ul>
<li>A Windows, macOS or Linux PC, or a Raspberry Pi 4/5 with a desktop</li>
<li>Python 3.10 or newer, with Tkinter (the python.org installer includes it)</li>
<li><a href="{PW}">PanelWorks</a>, free and MIT-licensed (pip install panelworks)</li>
<li>The project files: <a href="{REPO}">{REPO}</a></li>
<li><b>For a real antenna:</b> a Yaesu rotator with a GS-232B interface (the GS-232B lists the G-800/1000/2800 DXA and DXC, the G-5400B/5600B and G-5500, and the G-400 with a GX-500 adapter), or any controller that emulates it, plus either:
<ul>
<li>a USB-to-RS-232 adapter and a straight-through DB-9 female-to-female cable, or</li>
<li>an ESP32 and a MAX3232 RS-232 board, to put it on Wi-Fi</li>
</ul></li>
<li><b>For the model rotator:</b>
<ul>
<li>An ESP32 dev board (classic or S3), or an Arduino Uno, Nano or Mega</li>
<li>A 28BYJ-48 stepper with its ULN2003 driver board (usually sold together)</li>
<li>Six jumper wires and a USB cable</li>
<li>A pointer and a compass card: print hardware/compass-card.pdf from the project, glue it to thin card, and cut them out</li>
</ul></li>
<li>No hardware at all? Nothing else. The simulator stands in for the rotator.</li>
</ul>
"""

STEPS = [
    ("How It Works", ["how-it-connects.png"], """
<p>A GS-232B interface sits between the PC and the rotator's control box. The PC sends short text commands over a serial port (9600 baud, 8N1), each ending in a carriage return, and the interface turns the rotator and reports where it's pointing.</p>
<p>The panel does two things over and over:</p>
<ul>
<li>Twice a second it sends <b>C2</b>, "where are you pointing?", and the interface answers <b>AZ=052  EL=000</b>.</li>
<li>When you click the compass, it sends <b>M052</b>, "turn to 52 degrees".</li>
</ul>
<p>The needle only ever moves when the rotator answers, so it shows where the antenna <b>is</b>, not where you asked it to go. The gold marker on the rim shows the target.</p>
<p>Because the language is a standard, the same panel drives a real Yaesu GS-232B, my ESP32 model rotator, or the simulator, and the model rotator also works with hamlib's rotctl and the programs built on it.</p>
"""),
    ("The GS-232B Commands", [], """
<p>Here's the whole set the panel uses. Angles are always three digits, and every command ends with a carriage return (CR):</p>
<pre>Send       Meaning                              Reply
C2         where are you pointing?              AZ=123  EL=000  CR LF
C          azimuth only                         AZ=123  CR LF
M123       turn to 123 degrees                  CR
W123 045   turn to 123, elevation 45            CR
R / L      turn clockwise / counter-clockwise   CR
A / S      stop azimuth / stop everything       CR
X1 .. X4   speed, slowest to fastest            CR
(other)                                         ?&gt;</pre>
<p>I took the reply formats from hamlib's own GS-232B driver, so anything that works with hamlib works here. The older GS-232A answered +0123+0000 instead of AZ=123  EL=000.</p>
<p><b>The end stop.</b> A rotator can't spin round and round: the coax would wind up. It turns from a stop at north (0 degrees) clockwise to 360 (450 on some models), and never through the stop. So going from 350 to 10 degrees, it goes the long way, back through south. The panel draws the stop in red at the top of the compass so you know why it's taking the scenic route.</p>
"""),
    ("Run It Without a Rotator", ["panel-running.png"], """
<p>Install PanelWorks and get the project:</p>
<pre>python -m venv pw
pw\\Scripts\\python -m pip install "panelworks[all]"
git clone https://github.com/KK4HFJ/rotator-panelworks.git
cd rotator-panelworks</pre>
<p>(On Linux and macOS it's pw/bin/python.) Start the simulator in one window and the panel in another:</p>
<pre>python rotator_sim.py
..\\pw\\Scripts\\python -m panelworks Rotator.json --mcp none</pre>
<p>The link lamp turns green, "Rotator answering". Click anywhere on the compass and watch the needle swing round at about 6 degrees a second. In the screenshot the antenna was at 300 degrees and I asked for 52 (Europe from FN31). It's going the long way round, counter-clockwise through 263, because the end stop is at north.</p>
<p>Try the buttons too: CCW and CW turn until you press STOP (or it reaches a stop), and the slider sets the speed from X1 to X4.</p>
"""),
    ("The Serial Control: Connecting Without Code", ["designer-serial.png"], """
<p>Open the panel in the designer (python -m panelworks Rotator.json --design) and click <b>ser1</b> in the tray under the form. That one control is the whole link:</p>
<ul>
<li><b>Port:</b> ${ROTATOR_PORT:-socket://127.0.0.1:2323}. That reads the ROTATOR_PORT environment variable and falls back to the simulator. For a real rotator, set ROTATOR_PORT=COM5 (Windows: setx ROTATOR_PORT COM5, then open a new window) or /dev/ttyUSB0.</li>
<li><b>Settings:</b> 9600,n,8,1, the GS-232B's speed and framing.</li>
<li><b>Terminator:</b> LF. Replies end CR LF, so each line arrives in ser1_DataArrival in one piece.</li>
<li><b>AutoReconnect:</b> pull the USB cable and plug it back in, and it reopens by itself; the lamp goes red and then green again.</li>
</ul>
<p>One detail: commands must end with a carriage return, not a line feed, so the code sends them with ser1.Write(cmd + "\\r") rather than SendLine.</p>
"""),
    ("The Code: Replies Move the Needle", ["code-dataarrival.png"], """
<p>Press F7 for the Code window. Event procedures are Python functions named Object_Event, each getting the form as <b>f</b>, like VB's Me.</p>
<p>A Timer (tmrPoll, 500 ms) sends C2. Every reply lands in ser1_DataArrival. It skips the lone CRs that commands without data send back, logs a ?&gt; if the rotator didn't understand, and otherwise pulls the azimuth out of AZ=123  EL=000 with a regular expression:</p>
<pre>m = re.match(r"AZ=\\s*(\\d+)", line)
last_az, az = az, int(m.group(1))
f.shpLink.FillColor = "lime green"
show(f)</pre>
<p>show() updates the LED readout, works out "turning" by comparing the last two readings, clears the target when the antenna arrives, and redraws the compass. If replies stop for 3 seconds, the lamp turns gold: the port is open but nothing's answering.</p>
"""),
    ("A Compass You Click", [], """
<p>The compass is a PictureBox. Its Scale method makes the drawing easy: the centre is (0, 0), the rim is radius 1, and y goes up:</p>
<pre>f.picCompass.Scale(-1.25, 1.25, 1.25, -1.25)

def xy(deg, r):          # compass bearing -> x, y
    a = math.radians(deg)
    return r * math.sin(a), r * math.cos(a)</pre>
<p>draw() puts on the tick marks with Line, the N/E/S/W and 30-degree labels with Print, the red end stop, the gold target marker as a Polygon and the blue needle as another Polygon.</p>
<p>Clicking works backwards: the PictureBox reports the mouse in the same units, and atan2 turns x, y into a bearing (trimmed a little from Rotator.py):</p>
<pre>def picCompass_MouseMove(f, x, y):      # while dragging: show where you're aiming
    global aim
    aim = (math.degrees(math.atan2(x, y)) + 360) % 360
    draw(f)

def picCompass_Click(f, x, y):          # let go: send it
    go(f, (math.degrees(math.atan2(x, y)) + 360) % 360)</pre>
<p>go() sends M and the bearing as three digits (M052) and logs it.</p>
"""),
    ("Point at a Grid Square", ["code-grid.png"], """
<p>Hams swap Maidenhead grid squares all the time (EM66, JO01, PM95...). Type yours and the other station's, press <b>Point at it</b>, and the panel turns the antenna on the great-circle bearing:</p>
<ul>
<li>grid_to_latlon() turns a 4- or 6-character locator into the latitude and longitude of its centre.</li>
<li>path() works out the initial great-circle bearing and the distance (haversine, Earth radius 6371 km).</li>
<li><b>Long path</b> adds 180 degrees and takes the distance the other way round the world, for those mornings when the long path is open.</li>
</ul>
<p>As a check, FN31 (Connecticut) to JO01 (London) comes out at 52 degrees and 5,524 km, and FN31 to PM95 (Tokyo) at 334 degrees. Your own grid comes from the MY_GRID environment variable, so set it once (setx MY_GRID EM66) and it's filled in every time.</p>
<p>The bearing is from the centre of each square, so it's within a degree or two, which is plenty for a beam.</p>
"""),
    ("Connecting a Real GS-232B", ["gs232b-connect.png", "panel-south-450.png"], """
<p>The GS-232B is a little box that sits between the rotator's control box and your computer. It plugs into the controller's <b>EXT CONTROL</b> socket with its 5-pin cable, runs on <b>12 V DC</b> (70 mA), and talks to the computer on a <b>DB-9 RS-232</b> port at 9600 baud, 8N1. Two ways to reach that port:</p>
<ul>
<li><b>A. USB cable: the simple way, no ESP32 needed.</b> A USB-to-RS-232 adapter plus a <b>straight-through</b> DB-9 female-to-female cable (not a null-modem cable), and PanelWorks talks to the GS-232B directly. Set ROTATOR_PORT to the adapter's port: COM5 on Windows, /dev/ttyUSB0 on Linux or a Raspberry Pi (add yourself to the dialout group).</li>
<li><b>B. Wi-Fi: only if you want no cable to the shack PC.</b> An ESP32 and a MAX3232 board, wired as in the diagram, running firmware/gs232_bridge. It passes every byte straight through, so the panel connects with ROTATOR_PORT=socket://rotator.local:2323 (the board prints its IP address on USB at start-up, if .local names don't work on your network). Put your Wi-Fi name and password in secrets.h first.</li>
</ul>
<p><b>Turning the beam from far away</b> (across town, or from overseas): put the shack computer and your laptop or phone on the same private network with a VPN such as <b>Tailscale</b> (free for personal use). Then either run the panel in the shack with <b>--web --pin 4321</b> and open it in your phone's browser over Tailscale, or point a panel on your laptop at the shack (socket://shack-pc-name:2323 with the Wi-Fi bridge). <b>Never forward port 2323 on your router to the internet:</b> GS-232B has no password, so anyone who finds it could turn your antenna.</p>
<p><b>RS-232 is not 3.3 V logic.</b> It swings between about ±6 and ±12 V, so never wire the DB-9 straight to an ESP32 or a Raspberry Pi GPIO pin. That's what the MAX3232 is for. Before you connect anything, check with a meter: with the GS-232B switched on, its pin 2 sits at about −6 to −12 V against pin 5. That's the GS-232B's transmit line, and it goes to the MAX3232's R1IN.</p>
<p><b>First power-up:</b> the GS-232B picks its baud rate from the first few carriage returns it hears within 15 seconds of being switched on. Start the panel first, then switch the GS-232B on; the panel's "C2" twice a second does the rest, and the lamp goes green.</p>
<p><b>Calibrate it once</b> with any terminal program at 9600 baud, sending CR at the end of each line:</p>
<ul>
<li>Turn the rotator fully counter-clockwise from its control box, send O, then Y. That's zero.</li>
<li>Turn it fully clockwise, send F, and adjust the controller's OUT VOL ADJ until the reading matches your rotator's full turn (450 on a DXA/DXC series). Press Enter to finish. The GS-232B manual has the page for each rotator.</li>
</ul>
<p><b>Two settings for real rotators</b>, set like ROTATOR_PORT:</p>
<ul>
<li><b>ROTATOR_RANGE=450</b> for a 450-degree rotator (DXA/DXC series, G-5500). These turn a full circle plus another 90 degrees past the stop, so most bearings between the stop and 90 degrees past it can be reached two ways. The panel picks the shorter one: from 350 to 10 it carries on 20 degrees instead of going 340 degrees back round. It also sends P45 when it connects. ROTATOR_RANGE=360 sends P36, for a G-400.</li>
<li><b>ROTATOR_STOP=S</b> if your rotator's end stop is at <b>south</b>. Some controllers come set up that way. The GS-232B always counts from the stop, so "AZ=000" then means south; the panel adds 180 and shows true bearings, and draws the stop at the bottom of the compass.</li>
</ul>
<p>The second picture is the panel set up for a south-stop, 450-degree rotator: the red dot is the stop, and the red arc is the extra 90 degrees it can turn past it. I tested both settings against the simulator.</p>
<p>A word of honesty: I don't have a GS-232B. This step follows Yaesu's GS-232B manual and hamlib's GS-232B driver, and the bridge sketch hasn't been tried on a real GS-232B yet. If you try it, please tell me how it went in the comments.</p>
"""),
    ("Build the Model Rotator", ["wiring.png", "breadboard.jpg", "pointer-headings.jpg", "panel-com7.png"], """
<p>No rotator on the bench? Mine is a <b>28BYJ-48 stepper</b> with a pointer glued to the shaft, over a paper compass card. The sketch in firmware/gs232_rotator makes the board behave like a GS-232B, so the panel can't tell the difference.</p>
<ul>
<li><b>Wire it</b> as in the diagram:<ul>
<li>ULN2003 IN1–IN4 to GPIO 13, 14, 27, 33 on a classic ESP32, GPIO 4, 5, 6, 7 on an ESP32-S3, or D8–D11 on an Uno, Nano or Mega.</li>
<li>Power: + to 5 V and − to GND. An ESP32-S3 DevKit's 5V pin is an input only, so give the ULN2003 its own 5 V supply there, with the grounds joined.</li>
</ul></li>
<li><b>Upload</b> gs232_rotator.ino from the Arduino IDE, with gs232.h in the same folder.</li>
<li><b>Fix it down:</b> screw the motor's two tabs to a base (or tape it firmly), and fix the compass card to the same base. A loose motor twists under the shaft on long moves, which put my first test 5 degrees out after a full turn. Fixed down, it comes back within about a degree, which is just the gearbox's slack.</li>
<li><b>Zero it:</b> turn the pointer to north by hand before the first power-up. It saves the position to EEPROM after every move, so it remembers across power cycles. If it ever gets out of step, point it north and send O.</li>
<li>Set <b>ROTATOR_PORT</b> to the board's port and run the panel.</li>
</ul>
<p>The GS-232B part is in gs232.h, plain C++ with no Arduino calls, so I could test it on a PC first: 28 checks, from the replies to the long way round the end stop. Then on my classic ESP32: it builds in 21% of the flash, M090 swings the pointer a quarter turn clockwise in about 1.3 seconds, the panel drives it, and it remembers 120 degrees across a USB unplug. The 28BYJ-48's gearbox is about 63.68:1, which works out to 4076 half-steps per turn. Six full turns in a row landed back on my pencil mark, so that's right for mine; if yours creeps after a few turns, change STEPS_PER_REV (some are exactly 4096).</p><p>The second picture is mine on the breadboard: a classic ESP32 DevKit and the ULN2003 board. The third is the pointer sent to 0, 90, 180 and 270 degrees, with the motor screwed down: each lands on its mark. The fourth is the panel on my Windows PC driving the real thing on COM7: I pointed it at JO01, and it turned to 52 degrees and stopped there.</p><p>If yours turns the wrong way (some motors are wired the other way round), swap IN1 with IN4 and IN2 with IN3, or reverse the HALF_STEP table in the sketch.</p>
"""),
    ("It Works With hamlib Too", [], f"""
<p>Because the model rotator speaks real GS-232B, it isn't tied to this panel. <a href="{HAMLIB}">Hamlib</a>'s rotctl drives it as model 603 (GS-232B) or 611 (GS-232B azimuth):</p>
<pre>rotctl -m 603 -r COM5 -s 9600
P 120 0          (turn to 120)
p                (where are you?  120)
S                (stop)</pre>
<p>On Windows, hamlib 4.7.2's rotctl drove my ESP32 model rotator as both 603 and 611 (P 45 0, then p answered 45), and I tested the simulator against hamlib 4.5.5 on Linux too. Run rotctld with the same options and any program that talks to rotctld can point it, satellite trackers included.</p>
<p>One thing to know: only one program can have a serial port open at a time. Close the panel before pointing rotctl at the same port, or put rotctld in the middle and have everything talk to it.</p>
"""),
    ("Going Further", [], f"""
<ul>
<li><b>On your phone:</b> python -m panelworks Rotator.json --web --pin 4321 serves the same panel to any phone on your Wi-Fi, PIN-protected. Turn the beam from the couch.</li>
<li><b>With Claude:</b> leave out --mcp none and the panel is also an MCP server. Ask Claude to "point the beam at JO01".</li>
<li><b>Elevation:</b> the protocol already has W aaa eee and elevation replies. A second stepper and a few lines in gs232.h make an az/el model for satellite work.</li>
<li><b>A bigger model:</b> the same sketch drives any stepper through a proper driver board; change the step pins and STEPS_PER_REV.</li>
<li><b>Make it a program:</b> File, Make EXE packages the panel as one file that runs without Python installed.</li>
</ul>
<p>All the code, the simulator, the sketch and these screenshots are MIT-licensed on GitHub: <a href="{REPO}">{REPO}</a>. Questions and improvements are welcome in the comments, or as issues on GitHub.</p>
<p>73, Steve KK4HFJ</p>
"""),
]


def one_line(html):
    """Instructables turns every newline in a step body into <br>, so a newline between
    <li> tags shows as an empty bullet. Keep newlines only inside <pre>, as explicit <br>."""
    parts = re.split(r"(<pre>.*?</pre>)", html.strip(), flags=re.S)
    out = []
    for part in parts:
        if part.startswith("<pre>"):
            out.append(part.replace("\n", "<br>"))
        else:
            out.append(re.sub(r">\s+<", "><", part).replace("\n", " "))
    return "".join(out)


if __name__ == "__main__":
    data = {"title": TITLE, "intro": one_line(INTRO), "supplies": one_line(SUPPLIES),
            "steps": [{"title": t, "images": [RAW + i for i in imgs], "html": one_line(h)} for t, imgs, h in STEPS],
            "cover": RAW + "pointer-headings.jpg", "intro_images": [RAW + "pointer-headings.jpg", RAW + "panel-running.png"]}
    json.dump(data, open("instructable.json", "w"), indent=1)
    print(len(TITLE), "chars in title;", len(data["steps"]), "steps")
