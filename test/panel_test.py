"""End-to-end check of the panel against the simulator, driven through PanelWorks' MCP server.

    python rotator_sim.py --speed 30 -q &          (fast, so the test doesn't wait long)
    python -m panelworks Rotator.json --port 8765 &
    python test/panel_test.py

It clicks things the way you would and reads back what the panel shows.

    python test/panel_test.py --modes      a south-stop, 450-degree rotator instead:
        python rotator_sim.py --speed 30 --start 350 -q &
        ROTATOR_RANGE=450 ROTATOR_STOP=S python -m panelworks Rotator.json --port 8765 &
"""
import asyncio
import json
import sys

from mcp import ClientSession
try:
    from mcp.client.streamable_http import streamable_http_client as client
except ImportError:                                     # older mcp
    from mcp.client.streamable_http import streamablehttp_client as client

fails = 0


async def main():
    global fails
    async with client("http://127.0.0.1:8765/mcp") as ctx:
        async with ClientSession(ctx[0], ctx[1]) as s:
            await s.initialize()

            async def get(obj, prop):
                r = await s.call_tool("get_property", {"object": obj, "property": prop})
                t = " ".join(getattr(c, "text", "") for c in r.content)
                try:
                    return json.loads(t)
                except ValueError:
                    return t

            async def fire(obj, ev, args=None):
                await s.call_tool("fire_event", {"object": obj, "event": ev, "args": args or []})

            async def setp(obj, prop, v):
                await s.call_tool("set_property", {"object": obj, "property": prop, "value": v})

            def check(cond, msg, got=None):
                global fails
                print(("ok:   " if cond else "FAIL: ") + msg + ("" if cond else f"  (got {got!r})"))
                fails += 0 if cond else 1

            async def settle(seconds):
                await asyncio.sleep(seconds)

            await settle(2)
            if "--modes" in sys.argv:
                await modes(get, fire, setp, check, settle)
                print("\nall passed" if not fails else f"\n{fails} FAILED")
                return fails
            check(await get("shpLink", "FillColor") == "lime green", "link lamp green: the rotator answers",
                  await get("lblLink", "Caption"))
            check(str(await get("segAz", "Value")) in ("0", "0.0"), "heading 0 at start", await get("segAz", "Value"))

            # click the compass due east (x = 0.8, y = 0 in compass units)
            await fire("picCompass", "Click", [0.8, 0.0])
            await settle(0.3)
            check("90" in str(await get("lblTarget", "Caption")), "click east: target 90", await get("lblTarget", "Caption"))
            await settle(1.0)
            check(await get("lblMoving", "Caption") == "turning...", "it shows turning", await get("lblMoving", "Caption"))
            await settle(4.5)
            check(str(await get("segAz", "Value")) in ("90", "90.0"), "arrives at 90", await get("segAz", "Value"))
            check(await get("lblTarget", "Caption") == "target: --", "target cleared on arrival",
                  await get("lblTarget", "Caption"))

            # type a bearing
            await setp("txtBearing", "Text", "200")
            await fire("cmdGo", "Click")
            await settle(5)
            check(str(await get("segAz", "Value")) in ("200", "200.0"), "Go 200: arrives at 200", await get("segAz", "Value"))

            # turn by hand, then stop
            await fire("cmdCCW", "Click")
            await settle(1.5)
            await fire("cmdStop", "Click")
            await settle(1.2)
            a1 = await get("segAz", "Value")
            await settle(1.2)
            a2 = await get("segAz", "Value")
            check(float(a1) < 200 and a1 == a2, "CCW then STOP: it moved back and stayed put", (a1, a2))

            # speed
            await setp("sldSpeed", "Value", 2)
            await fire("sldSpeed", "Change")
            check("X2" in await get("lblSpeed", "Caption"), "speed slider: X2", await get("lblSpeed", "Caption"))
            await setp("sldSpeed", "Value", 4)
            await fire("sldSpeed", "Change")

            # grid square: FN31 -> JO01 (London) is about 52 degrees, 5,500 km
            await setp("txtMyGrid", "Text", "FN31")
            await setp("txtDxGrid", "Text", "JO01")
            await fire("cmdPoint", "Click")
            cap = await get("lblPath", "Caption")
            check(cap.startswith("short path: 52 deg"), "FN31 -> JO01: short path 52 deg", cap)
            await settle(6)
            check(str(await get("segAz", "Value")) in ("52", "52.0"), "and the rotator turns to 52", await get("segAz", "Value"))
            await setp("chkLong", "Value", 1)
            await fire("cmdPoint", "Click")
            cap = await get("lblPath", "Caption")
            check(cap.startswith("long path: 232 deg"), "long path: 232 deg", cap)
            await setp("chkLong", "Value", 0)
            await setp("txtDxGrid", "Text", "ZZ99")
            await fire("cmdPoint", "Click")
            check("isn't a grid square" in await get("lblPath", "Caption"), "a bad grid is refused, nothing sent",
                  await get("lblPath", "Caption"))
            await settle(6)

    print("\nall passed" if not fails else f"\n{fails} FAILED")
    return fails


async def modes(get, fire, setp, check, settle):
    """South stop, 450 degrees. The simulator starts at raw 350: 350 + 180 = true 170."""
    def val(v):
        return round(float(v))
    check(await get("shpLink", "FillColor") == "lime green", "link lamp green", await get("lblLink", "Caption"))
    check(val(await get("segAz", "Value")) == 170, "raw 350 shows as true 170 (stop at south)",
          await get("segAz", "Value"))
    # 190 true = raw 10 or raw 370. From raw 350, 370 is 20 degrees away; 10 is 340 the other way.
    await setp("txtBearing", "Text", "190")
    await fire("cmdGo", "Click")
    await settle(0.3)
    check("190" in await get("lblTarget", "Caption"), "Go 190: target shows 190", await get("lblTarget", "Caption"))
    await settle(2.5)                                    # 20 degrees at 30/s; the long way takes 11 s
    check(val(await get("segAz", "Value")) == 190, "arrives at 190 within 3 s: it used the overlap",
          await get("segAz", "Value"))
    # click due north: true 0 = raw 180, the middle of its range. From raw 370 it turns back
    # counter-clockwise 190 degrees (through west), never through the stop at south.
    await fire("picCompass", "Click", [0.0, 0.8])
    await settle(0.3)
    check("target: 0 deg" == await get("lblTarget", "Caption"), "click north: target 0", await get("lblTarget", "Caption"))
    await settle(7.5)                                    # raw 370 -> 180: 190 degrees
    check(val(await get("segAz", "Value")) == 0, "arrives at north", await get("segAz", "Value"))
    # 10 true = raw 190 (190 + 360 is past 450, so there's only one way)
    await setp("txtBearing", "Text", "10")
    await fire("cmdGo", "Click")
    await settle(1.5)
    check(val(await get("segAz", "Value")) == 10, "Go 10: arrives at 10", await get("segAz", "Value"))


sys.exit(1 if asyncio.run(main()) else 0)
