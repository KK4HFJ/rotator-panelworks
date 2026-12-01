# Event procedures for Rotator: a desk panel for an antenna rotator with a Yaesu GS-232B
# computer interface (the real one, the ESP32 model rotator in firmware/, or rotator_sim.py).
#
# The ser1 Serial control (in the tray) is the link. Its Port is
#     ${ROTATOR_PORT:-socket://127.0.0.1:2323}
# so with nothing set it talks to the simulator (python rotator_sim.py). For hardware:
#     set ROTATOR_PORT=COM5          (Linux: /dev/ttyUSB0 or /dev/ttyACM0)    9600 8N1
# (Windows: setx ROTATOR_PORT COM5, then open a new Command Prompt; Linux/macOS: export.)
#
# GS-232B in one breath: "C2" asks where it's pointing ("AZ=123  EL=000"), "M123" turns it to
# 123 degrees, "R"/"L" turn clockwise/counter-clockwise, "S" stops, "X1".."X4" set the speed.
# Every command ends with a carriage return. The panel asks twice a second and moves the
# needle only when the rotator answers: the needle is where the antenna IS, not where we
# asked it to go.
#
# Two settings for real rotators (environment variables, like ROTATOR_PORT):
#     ROTATOR_RANGE=450   a 450-degree rotator (G-800/1000/2800DXA, G-5500): it can turn 90
#                         degrees past its stop, so the panel uses that overlap to take the
#                         shorter way, and sends P45 when it connects. (ROTATOR_RANGE=360
#                         sends P36.) Not set: 360, and the panel sends neither.
#     ROTATOR_STOP=S      the rotator's end stop is at south (some controllers are south-
#                         centred). The GS-232B always counts from the stop, so AZ=000 means
#                         south; the panel adds 180 to show true bearings. Default: N.
# Everything the panel shows and you type is a true compass bearing; "raw" angles are the
# rotator's own, counted clockwise from its stop.

import math
import os
import re
import time

az = None              # where the rotator says it's pointing
last_az = None         # the reading before, to see whether it's turning
target = None          # where we asked it to go (None after a stop)
aim = None             # while dragging on the compass: the bearing under the mouse
last_answer = 0.0      # time of the rotator's last reply
RANGE_SET = os.environ.get("ROTATOR_RANGE", "").strip()
MAX_AZ = 450 if RANGE_SET == "450" else 360               # raw clockwise end stop
OFFSET = 180 if os.environ.get("ROTATOR_STOP", "N").strip().upper().startswith("S") else 0


# ---- helpers ---------------------------------------------------------------------------

def log(f, text):
    f.lstLog.AddItem(time.strftime("%H:%M:%S ") + text, 0)
    if f.lstLog.ListCount > 200:
        f.lstLog.RemoveItem(200)


def send(f, cmd):
    """GS-232 wants a carriage return after every command, so write it ourselves."""
    if f.ser1.PortOpen:
        f.ser1.Write(cmd + "\r")


def true_of(raw):
    """The rotator's angle -> compass bearing."""
    return (raw + OFFSET) % 360


def raw_for(bearing, now=None):
    """Compass bearing -> the rotator angle to send. A bearing can be reachable two ways (on a
    450-degree rotator, or right at the stop): take the one nearest where it is now."""
    r = (int(round(bearing)) - OFFSET) % 360
    ways = [a for a in (r, r + 360) if a <= MAX_AZ]
    if now is None:
        return ways[0]
    return min(ways, key=lambda a: abs(a - now))


def go(f, bearing):
    global target
    target = raw_for(bearing, az)
    send(f, f"M{target:03d}")
    note = f" (rotator {target})" if target != true_of(target) else ""
    log(f, f"turn to {true_of(target)} degrees{note}")
    show(f)


# ---- the link ----------------------------------------------------------------------------

def Form_Load(f):
    f.picCompass.Scale(-1.25, 1.25, 1.25, -1.25)      # centre (0, 0), y up
    f.txtMyGrid.Text = os.environ.get("MY_GRID", "FN31")
    draw(f)
    log(f, "panel started, rotator at " + os.environ.get("ROTATOR_PORT", "socket://127.0.0.1:2323 (simulator)"))
    log(f, f"{MAX_AZ}-degree rotator, end stop at {'south' if OFFSET else 'north'}")


def ser1_Connected(f):
    f.shpLink.FillColor = "gold"
    f.lblLink.Caption = f"Port open ({f.ser1.DeviceName}), asking the rotator..."
    f.tmrPoll.Enabled = True
    if RANGE_SET in ("360", "450"):
        send(f, "P36" if MAX_AZ == 360 else "P45")
    send(f, "C2")


def ser1_Disconnected(f):
    f.shpLink.FillColor = "red"
    f.lblLink.Caption = "Lost the rotator - retrying..."
    f.tmrPoll.Enabled = False
    log(f, "link down")


def ser1_Error(f, message):
    f.shpLink.FillColor = "red"
    m = message.lower()
    if "refused" in m or "10061" in m:
        f.lblLink.Caption = "Nothing at that address yet (is rotator_sim.py running?) - retrying..."
    elif "cannot find" in m or "no such file" in m or "could not open" in m:
        f.lblLink.Caption = "Rotator not plugged in - retrying..."
    else:
        f.lblLink.Caption = "Lost the rotator - retrying..."
    log(f, message[:90])


def tmrPoll_Timer(f):
    send(f, "C2")
    if last_answer and time.monotonic() - last_answer > 3:
        f.shpLink.FillColor = "gold"
        f.lblLink.Caption = "Port open, but the rotator isn't answering"


def ser1_DataArrival(f, line):
    """Replies end in CR LF; commands without data get a lone CR, which we skip."""
    global az, last_az, last_answer
    line = line.strip()
    if not line:
        return
    if line.startswith("?"):
        log(f, "the rotator didn't understand the last command")
        return
    m = re.match(r"AZ=\s*(\d+)", line)
    if not m:
        log(f, "unexpected reply: " + line[:60])
        return
    last_answer = time.monotonic()
    last_az, az = az, int(m.group(1))
    f.shpLink.FillColor = "lime green"
    f.lblLink.Caption = f"Rotator answering on {f.ser1.DeviceName}"
    show(f)


# ---- showing it ----------------------------------------------------------------------------

def show(f):
    global target
    if az is not None:
        f.segAz.Value = true_of(az)
    turning = az is not None and last_az is not None and az != last_az
    if target is not None and az == target and not turning:
        log(f, f"arrived at {az} degrees")
        target = None
    f.lblTarget.Caption = f"target: {true_of(target)} deg" if target is not None else "target: --"
    f.lblMoving.Caption = "turning..." if turning else "stopped"
    f.lblMoving.ForeColor = "dark orange" if turning else "black"
    draw(f)


def xy(deg, r):
    """Compass bearing (0 = north, clockwise) and radius -> picture units (y up)."""
    a = math.radians(deg)
    return r * math.sin(a), r * math.cos(a)


def draw(f):
    p = f.picCompass
    p.Cls()
    p.Circle(0, 0, 1.0, "gray45", width=2)
    p.Circle(0, 0, 0.62, "gray25")
    for d in range(0, 360, 10):
        x1, y1 = xy(d, 1.0)
        x2, y2 = xy(d, 0.9 if d % 30 else 0.84)
        p.Line(x1, y1, x2, y2, "gray60" if d % 30 else "gray85", width=1 if d % 30 else 2)
    for d in range(30, 360, 30):
        if d % 90:
            x, y = xy(d, 0.74)
            p.Print(str(d), x, y, "gray70", anchor="center")
    for d, name in ((0, "N"), (90, "E"), (180, "S"), (270, "W")):
        x, y = xy(d, 0.73)
        p.Print(name, x, y, "white", anchor="center")
    # the end stop: a rotator turns from here clockwise to MAX_AZ, never through it
    if MAX_AZ > 360:                                          # the overlap past the stop
        for d in range(OFFSET, OFFSET + MAX_AZ - 360, 3):
            p.Line(*xy(d, 1.04), *xy(d + 3, 1.04), "#d62728", width=3)
    sx, sy = xy(OFFSET, 1.1)
    p.Circle(sx, sy, 0.05, "#d62728", fill="#d62728")
    p.Print("stop", *xy(OFFSET + 9, 1.17), "#d62728", anchor="center")
    if aim is not None:                                       # where you're about to send it
        x, y = xy(aim, 1.0)
        p.Line(0, 0, x, y, "gray60", width=1)
        p.Print(f"{aim:.0f}", *xy(aim, 1.12), "gray80", anchor="center")
    if target is not None:                                    # where it's going
        tb = true_of(target)
        tx, ty = xy(tb, 1.0)
        lx, ly = xy(tb - 4, 1.12)
        rx, ry = xy(tb + 4, 1.12)
        p.Polygon([(tx, ty), (lx, ly), (rx, ry)], "gold", fill="gold")
    if az is not None:                                        # where it IS
        a = true_of(az)
        tip = xy(a, 0.95)
        left = xy(a - 90, 0.06)
        right = xy(a + 90, 0.06)
        tail = xy(a + 180, 0.25)
        p.Polygon([tip, left, tail, right], "white", fill="dodger blue")
    p.Circle(0, 0, 0.05, "white", fill="gray30")


# ---- the compass: drag to aim, let go (click) to send ------------------------------------

def bearing_at(x, y):
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def picCompass_MouseDown(f, x, y):
    global aim
    aim = bearing_at(x, y)
    draw(f)


def picCompass_MouseMove(f, x, y):
    global aim
    aim = bearing_at(x, y)
    draw(f)


def picCompass_Click(f, x, y):
    global aim
    aim = None
    if x * x + y * y < 0.05 ** 2:                             # the hub: no direction
        draw(f)
        return
    go(f, bearing_at(x, y))


# ---- buttons -------------------------------------------------------------------------------

def cmdCW_Click(f):
    global target
    target = None
    send(f, "R")
    log(f, "turning clockwise")


def cmdCCW_Click(f):
    global target
    target = None
    send(f, "L")
    log(f, "turning counter-clockwise")


def cmdStop_Click(f):
    global target
    target = None
    send(f, "S")
    log(f, "stop")
    show(f)


def sldSpeed_Change(f):
    v = int(f.sldSpeed.Value)
    names = {1: "slowest", 2: "slow", 3: "fast", 4: "fastest"}
    f.lblSpeed.Caption = f"Speed X{v} ({names[v]})"
    send(f, f"X{v}")


def cmdGo_Click(f):
    t = f.txtBearing.Text.strip()
    if not re.fullmatch(r"\d{1,3}", t) or int(t) > 360:
        log(f, "bearing must be 0 to 360")
        return
    go(f, int(t))


def txtBearing_KeyPress(f, key_ascii):
    if key_ascii == 13:                                       # Enter
        cmdGo_Click(f)


# ---- grid squares: bearing and distance on the great circle ------------------------------

def grid_to_latlon(grid):
    """Maidenhead locator (4 or 6 characters) -> the latitude, longitude of its centre."""
    g = grid.strip().upper()
    if not re.fullmatch(r"[A-R]{2}\d{2}([A-X]{2})?", g):
        raise ValueError(f"{grid!r} isn't a grid square (like EM66 or EM66pd)")
    lon = (ord(g[0]) - 65) * 20 - 180 + int(g[2]) * 2
    lat = (ord(g[1]) - 65) * 10 - 90 + int(g[3])
    if len(g) == 6:
        lon += (ord(g[4]) - 65 + 0.5) * 2 / 24
        lat += (ord(g[5]) - 65 + 0.5) * 1 / 24
    else:
        lon += 1.0
        lat += 0.5
    return lat, lon


def path(frm, to):
    """Short-path bearing (degrees) and distance (km) from one lat/lon to another."""
    la1, lo1, la2, lo2 = map(math.radians, (*frm, *to))
    dlo = lo2 - lo1
    b = math.atan2(math.sin(dlo) * math.cos(la2),
                   math.cos(la1) * math.sin(la2) - math.sin(la1) * math.cos(la2) * math.cos(dlo))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin(dlo / 2) ** 2
    km = 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))
    return (math.degrees(b) + 360) % 360, km


def cmdPoint_Click(f):
    try:
        me = grid_to_latlon(f.txtMyGrid.Text)
        dx = grid_to_latlon(f.txtDxGrid.Text)
    except ValueError as e:
        f.lblPath.Caption = str(e)
        return
    deg, km = path(me, dx)
    which = "short path"
    if f.chkLong.Value:
        deg, km, which = (deg + 180) % 360, 40030.0 - km, "long path"
    f.lblPath.Caption = f"{which}: {deg:.0f} deg, {km:,.0f} km ({km * 0.621371:,.0f} mi)"
    log(f, f"{f.txtMyGrid.Text.upper()} -> {f.txtDxGrid.Text.upper()}: {which} {deg:.0f} deg, {km:,.0f} km")
    go(f, deg)
