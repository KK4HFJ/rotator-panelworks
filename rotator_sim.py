#!/usr/bin/env python3
"""A pretend antenna rotator with a Yaesu GS-232B interface, so you can run the panel
with no rotator at all.

    python rotator_sim.py                 # listens on 127.0.0.1:2323
    python rotator_sim.py --port 2323 --speed 6 --start 90

The panel's serial port is socket://127.0.0.1:2323 by default, so start this first.
It turns like a real rotator, about 6 degrees a second (a Yaesu G-450 takes about a
minute for a full turn), never through the end stop at north, and answers the same
commands and replies as the ESP32 sketch (firmware/gs232_rotator):

    C   -> AZ=123          C2 -> AZ=123  EL=000      B -> EL=000
    Maaa, Waaa eee, R, L, A, S, X1-X4, P36, P45, O  -> a bare CR
    anything else -> ?>
Replies with data end in CR LF; the others are a single CR, as on a GS-232B.
"""
import argparse
import socket
import threading
import time


class Rotator:
    """Position in degrees, moving towards a target at a speed set by X1..X4."""

    def __init__(self, speed=6.0, start=0.0):
        self.full = speed                 # degrees per second at X4
        self.az = float(start)
        self.target = float(start)
        self.speed = 4
        self.max_az = 360
        self.t = time.monotonic()
        self.lock = threading.Lock()

    def update(self):
        now = time.monotonic()
        step = (now - self.t) * self.full * self.speed / 4
        self.t = now
        if self.target > self.az:
            self.az = min(self.target, self.az + step)
        elif self.target < self.az:
            self.az = max(self.target, self.az - step)

    def command(self, c):
        """One command (no line end) -> the reply to send."""
        with self.lock:
            self.update()
            c = c.strip().upper()
            if c == "C":
                return f"AZ={round(self.az):03d}\r\n"
            if c == "C2":
                return f"AZ={round(self.az):03d}  EL=000\r\n"
            if c == "B":
                return "EL=000\r\n"
            if c[:1] in ("M", "W"):
                deg = c[1:].split(" ")[0]
                if deg.isdigit() and len(deg) <= 3 and int(deg) <= self.max_az:
                    self.target = float(deg)
                    return "\r"
                return "?>\r\n"
            if c == "R":
                self.target = float(self.max_az)
                return "\r"
            if c == "L":
                self.target = 0.0
                return "\r"
            if c in ("A", "S"):
                self.target = self.az
                return "\r"
            if c in ("E", "U", "D"):
                return "\r"
            if len(c) == 2 and c[0] == "X" and c[1] in "1234":
                self.speed = int(c[1])
                return "\r"
            if c == "P36":
                self.max_az = 360
                self.target = min(self.target, 360.0)
                return "\r"
            if c == "P45":
                self.max_az = 450
                return "\r"
            if c == "O":
                self.az = self.target = 0.0
                return "\r"
            return "?>\r\n"

    def status(self):
        with self.lock:
            self.update()
            moving = "turning" if abs(self.target - self.az) > 0.01 else "stopped"
            return f"az {self.az:6.1f}  target {self.target:5.1f}  X{self.speed}  {moving}"


def serve_client(conn, addr, rot, verbose):
    print(f"client {addr[0]}:{addr[1]} connected")
    buf = b""
    try:
        while True:
            data = conn.recv(256)
            if not data:
                break
            buf += data
            while True:
                cut = min((i for i in (buf.find(b"\r"), buf.find(b"\n")) if i >= 0), default=-1)
                if cut < 0:
                    break
                line, buf = buf[:cut].decode("ascii", "replace"), buf[cut + 1:]
                if not line.strip():
                    continue                     # hamlib sends an extra CR after W
                reply = rot.command(line)
                conn.sendall(reply.encode())
                if verbose and line.strip().upper() not in ("C", "C2"):
                    print(f"  {line.strip():10s} -> {reply.strip() or '(CR)'}")
    except OSError:
        pass
    finally:
        conn.close()
        print(f"client {addr[0]}:{addr[1]} left")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=2323)
    ap.add_argument("--speed", type=float, default=6.0, help="degrees per second at X4 (default 6)")
    ap.add_argument("--start", type=float, default=0.0, help="starting azimuth (default 0, north)")
    ap.add_argument("-q", "--quiet", action="store_true")
    args = ap.parse_args()

    rot = Rotator(args.speed, args.start)
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((args.host, args.port))
    srv.listen(4)
    print(f"GS-232B rotator simulator on {args.host}:{args.port} (socket://{args.host}:{args.port})")

    def ticker():
        last = None
        while True:
            s = rot.status()
            if s != last and not args.quiet:
                print(s)
                last = s
            time.sleep(2)
    threading.Thread(target=ticker, daemon=True).start()

    while True:
        conn, addr = srv.accept()
        threading.Thread(target=serve_client, args=(conn, addr, rot, not args.quiet), daemon=True).start()


if __name__ == "__main__":
    main()
