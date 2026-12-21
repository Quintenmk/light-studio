"""Philips Hue: finding and connecting a bridge, and streaming to an entertainment area.

Uses the bridge's version 2 interface: an area is a list of channels, each with its place in the room.
A gradient strip has several channels, a normal lamp has one.
"""
import http.client
import json
import select
import socket
import ssl
import struct
import threading
import time
import urllib.error
import urllib.request

import paths
from hue_stream import Dtls
from shapes import Light, Unit
from source import Lost, Source

FILE = paths.DATA / "hue.json"  # holds the keys of your bridge: private, never in the repository
MOST_CHANNELS = 20


# ---- finding a bridge ------------------------------------------------------------------
def _ask_network(wait=2.0):
    """Ask the home network itself (mDNS). Returns the addresses that answer as a Hue bridge."""
    question = struct.pack(">6H", 0, 0, 1, 0, 0, 0) + b"\x04_hue\x04_tcp\x05local\0" + struct.pack(">HH", 12, 0x8001)
    found = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.sendto(question, ("224.0.0.251", 5353))
        end = time.monotonic() + wait
        while (left := end - time.monotonic()) > 0 and select.select([s], [], [], left)[0]:
            data, (address, _) = s.recvfrom(9000)
            if b"_hue" in data and address not in found:
                found.append(address)
    return found


def about(address):
    """The bridge's own name and number, or None if there is no bridge at this address."""
    try:
        with urllib.request.urlopen(f"http://{address}/api/0/config", timeout=3) as reply:
            data = json.loads(reply.read())
        return {"address": address, "id": data["bridgeid"].lower(), "name": data.get("name", "Hue Bridge")}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, http.client.HTTPException):
        return None


def discover():
    """Every bridge at home: ask the network first, and Philips' own finder only if that stays silent."""
    try:
        addresses = _ask_network()
    except OSError:
        addresses = []
    bridges = [b for b in map(about, addresses) if b]
    if not bridges:
        try:
            with urllib.request.urlopen("https://discovery.meethue.com/", timeout=5) as reply:
                addresses = [item["internalipaddress"] for item in json.loads(reply.read())]
            bridges = [b for b in map(about, addresses) if b]
        except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
            pass
    return bridges


def press_button(bridge, stop, wait=45):
    """Wait until the round button is pressed; returns the new connection, or None if it never was."""
    body = json.dumps({"devicetype": "light_studio#windows", "generateclientkey": True}).encode()
    end = time.monotonic() + wait
    while time.monotonic() < end and not stop.is_set():
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://{bridge['address']}/api", body), timeout=4) as r:
                answer = json.loads(r.read())[0]
            if "success" in answer:
                good = answer["success"]
                return {"bridge": bridge["address"], "id": bridge["id"], "key": good["username"],
                        "clientkey": good["clientkey"]}
        except (OSError, ValueError, KeyError, IndexError, http.client.HTTPException):
            pass
        stop.wait(1)
    return None


def saved():
    """The saved connection; the first time, take over the one version 4 made."""
    conf = paths.read_json(FILE)
    if conf is None:
        old = paths.find("hue.json")
        conf = paths.read_json(old) if old else None
    return conf if conf and all(conf.get(k) for k in ("bridge", "key", "clientkey")) else None


def save(conf):
    paths.write_json(FILE, conf)


# ---- talking to it ------------------------------------------------------------------------
class Bridge:
    def __init__(self, conf):
        self.conf = conf
        # The bridge signs its own certificate, so it can't be checked the usual way; this stays inside the home network
        self.context = ssl.create_default_context()
        self.context.check_hostname, self.context.verify_mode = False, ssl.CERT_NONE

    def _open(self, method, path, body=None):
        request = urllib.request.Request(
            f"https://{self.conf['bridge']}{path}", None if body is None else json.dumps(body).encode(),
            {"hue-application-key": self.conf["key"], "Content-Type": "application/json"}, method=method)
        return urllib.request.urlopen(request, timeout=4, context=self.context)

    def ask(self, method, path, body=None):
        with self._open(method, "/clip/v2/resource/" + path, body) as reply:
            return json.loads(reply.read())["data"]

    def identity(self):
        """The name the stream signs in with."""
        with self._open("GET", "/auth/v1") as reply:
            return reply.headers.get("hue-application-id") or self.conf["key"]

    def areas(self):
        return self.ask("GET", "entertainment_configuration")


def area_units(bridge_id, area, services, devices):
    """One unit per lamp in the area, with one light per channel."""
    owner = {s["id"]: s.get("owner", {}).get("rid") for s in services}
    names = {d["id"]: d["metadata"]["name"] for d in devices}
    lamps = {}
    for channel in area["channels"][:MOST_CHANNELS]:
        members = channel.get("members") or [{}]
        rid = members[0].get("service", {}).get("rid", f"channel {channel['channel_id']}")
        lamps.setdefault(rid, []).append(channel)
    units = []
    for rid, channels in lamps.items():
        # in the room: x from -1 (left) to 1 (right), y from -1 to 1 (at the screen)
        spots = [(9.125 + 13.4 * c["position"]["x"], 3.1 - 5 * c["position"]["y"]) for c in channels]
        x, y = (sum(v) / len(spots) for v in zip(*spots))
        if len(channels) == 1:
            lights = [Light()]
        elif max(abs(a - x) + abs(b - y) for a, b in spots) < 0.5:  # all on one spot: draw it as a strip
            lights = [Light((i - (len(channels) - 1) / 2) * 1.5, t=i / (len(channels) - 1)) for i in range(len(channels))]
        else:
            lights = [Light(a - x, b - y, t=i / (len(channels) - 1)) for i, (a, b) in enumerate(spots)]
        units.append(Unit(f"hue|{bridge_id}|{rid}", names.get(owner.get(rid), "Hue light"), "light", lights,
                          sparse=True, spot=(x, y), addr=[c["channel_id"] for c in channels]))
    return units


def frame(area_id, channels, sequence=0):
    """channels: (channel number, (r, g, b) from 0 to 1). A version 2 stream message, in RGB."""
    out = b"HueStream" + bytes([2, 0, sequence & 255, 0, 0, 0, 0]) + area_id.encode("ascii")
    for number, color in channels:
        out += struct.pack(">BHHH", number, *(round(65535 * min(1.0, max(0.0, v))) for v in color))
    return out


class Hue(Source):
    name = "Philips Hue"
    RATE, AHEAD = 50, 0.04
    LOOK = 30.0

    def __init__(self, hub, conf=None, make_bridge=Bridge, make_link=Dtls):
        super().__init__(hub)
        self.conf = conf if conf is not None else saved()
        self.make_bridge, self.make_link = make_bridge, make_link
        self.bridge = self.link = self.area = None
        self.areas = []        # (id, name) to choose from
        self.sequence = 0
        self.trouble = None    # what the watcher noticed while streaming
        self.watch_stop = None
        self.taken_over = False
        self.searched = -60.0

    def connect_to(self, conf):
        """A bridge was just connected (or another area chosen)."""
        self.conf, self.bridge = conf, None
        save(conf)
        self.trouble = "Connecting to the Hue bridge..."
        self.look_now()

    def _find_again(self):
        """The bridge may have a new address: look for the same bridge number."""
        wanted = (self.conf.get("id") or "").lower()
        if not wanted or time.monotonic() - self.searched < 60:
            return False
        self.searched = time.monotonic()
        for bridge in discover():
            if bridge["id"] == wanted and bridge["address"] != self.conf["bridge"]:
                self.conf = {**self.conf, "bridge": bridge["address"]}
                save(self.conf)
                return True
        return False

    def look(self):
        if not self.conf:
            self.areas, self.area = [], None
            return []
        if self.link:  # streaming: the watcher keeps an eye on it
            return self.units
        self.bridge = self.make_bridge(self.conf)
        try:
            areas = self.bridge.areas()
            services, devices = self.bridge.ask("GET", "entertainment"), self.bridge.ask("GET", "device")
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise Lost("The Hue bridge no longer knows Light Studio: connect it again") from None
            raise Lost(f"The Hue bridge answered with an error ({error.code})") from None
        except (OSError, ValueError, KeyError, http.client.HTTPException):
            if self._find_again():
                raise Lost("The Hue bridge has a new address; connecting again") from None
            raise Lost("The Hue bridge does not answer") from None
        if not self.conf.get("id"):  # taken over from version 4: remember which bridge it is
            info = about(self.conf["bridge"])
            if info:
                self.conf = {**self.conf, "id": info["id"]}
                save(self.conf)
        self.areas = [(a["id"], a["metadata"]["name"]) for a in areas]
        chosen = self.conf.get("area")
        self.area = next((a for a in areas if chosen and chosen in (a["id"], (a.get("id_v1") or "").split("/")[-1])),
                         areas[0] if areas else None)
        if not self.area:
            raise Lost("Make an entertainment area in the Hue app first (Settings > Entertainment areas)")
        return area_units(self.conf.get("id", "bridge"), self.area, services, devices)

    def _busy_with(self):
        """Is another program streaming to this area?"""
        area = next((a for a in self.bridge.areas() if a["id"] == self.area["id"]), None)
        if not area:
            return "gone"
        return "other" if area.get("status") == "active" and \
            (area.get("active_streamer") or {}).get("rid") != self.identity else area.get("status")

    def take(self, units):
        if self.link:
            return
        self.trouble = None
        self.identity = self.bridge.identity()
        if self._busy_with() == "other":
            raise Lost("Another app (like Hue Sync) is using the Hue lights; stop it there first")
        path = f"entertainment_configuration/{self.area['id']}"
        self.bridge.ask("PUT", path, {"action": "start"})
        for attempt in range(3):  # the bridge sometimes needs a moment after the area is claimed
            try:
                self.link = self.make_link(self.conf["bridge"], self.identity.encode(),
                                           bytes.fromhex(self.conf["clientkey"]))
                break
            except OSError:
                if attempt == 2:
                    self.bridge.ask("PUT", path, {"action": "stop"})
                    raise Lost("The Hue bridge refused the live connection") from None
                time.sleep(0.5)
        self.watch_stop = threading.Event()
        threading.Thread(target=self._watch, args=(self.watch_stop,), daemon=True).start()

    def _watch(self, stop, every=4.0):
        """Updates to the bridge are never confirmed, so ask now and then whether they still arrive."""
        failed = 0
        while not stop.wait(every):
            try:
                state = self._busy_with()
                failed = 0
                if state != "active" and not stop.is_set():
                    self.taken_over = state == "other"
                    self.trouble = "Another app took over the Hue lights" if state == "other" else \
                        "The Hue lights stopped listening; connecting again"
                    return
            except Exception:  # noqa: BLE001 - any failure to ask counts
                failed += 1
                if failed == 2 and not stop.is_set():
                    self.trouble = "The Hue bridge does not answer; trying again"
                    return

    def show(self, frames):
        if self.trouble:
            raise Lost(self.trouble)
        level = self.hub.hue_brightness()
        lit = {u.id: colors for u, colors in frames}
        channels = []
        for unit in self.units:  # lamps that are switched off here stay dark
            for number, color in zip(unit.addr, lit.get(unit.id) or [(0, 0, 0)] * len(unit.addr)):
                channels.append((number, tuple(v * level for v in color)))
        self.sequence += 1
        self.link.send(frame(self.area["id"], channels, self.sequence))

    def release(self):
        self.drop()

    def drop(self):
        if self.watch_stop:
            self.watch_stop.set()
        link, self.link, self.trouble = self.link, None, None
        mine, self.taken_over = not self.taken_over, False
        if link:
            link.close()
        if link and mine:  # never stop another app's stream
            try:
                self.bridge.ask("PUT", f"entertainment_configuration/{self.area['id']}", {"action": "stop"})
            except (OSError, ValueError, KeyError, http.client.HTTPException):
                pass
