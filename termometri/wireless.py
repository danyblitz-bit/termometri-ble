"""Ingressi di sola lettura per sensori e gateway della rete locale."""

from dataclasses import dataclass
import http.client
from ipaddress import ip_address, ip_network
from hashlib import sha256
import json
import re
from math import isfinite
from threading import Thread, Event
from time import time
from urllib.parse import urlsplit

from .protocol import Sample

PATHS = {
    "Shelly RPC": "/rpc/Shelly.GetStatus",
    "Shelly H&T": "/status",
    "HTTP JSON": "/status",
    "MQTT": "",
}
NETWORKS = tuple(
    ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8")
)


@dataclass(frozen=True)
class Source:
    label: str
    kind: str
    host: str
    channel: str = ""
    seconds: int = 60

    def __post_init__(self):
        if not self.label.strip() or self.kind not in PATHS:
            raise ValueError("Inserisci nome e protocollo.")
        if not re.fullmatch(r"[0-9.]+(?::[0-9]{1,5})?", self.host):
            raise ValueError("Usa l’indirizzo IP locale, senza credenziali.")
        url = urlsplit("//" + self.host)
        try:
            ip = ip_address(url.hostname)
            if not any(ip in net for net in NETWORKS) or url.port == 0:
                raise ValueError
        except ValueError:
            raise ValueError("Serve un IPv4 di rete locale ed eventualmente una porta.") from None
        if not 10 <= self.seconds <= 3600:
            raise ValueError("Intervallo non valido.")
        if self.kind == "MQTT" and (
            not self.channel
            or len(self.channel.encode()) > 65535
            or any(x in self.channel for x in ("+", "#", "\0"))
        ):
            raise ValueError("Indica un singolo topic MQTT.")
        if self.kind == "HTTP JSON" and (
            not self.channel.startswith("/")
            or self.channel.startswith("//")
            or not self.channel.isascii()
            or not self.channel.isprintable()
            or any(ch in self.channel for ch in "?@# ")
        ):
            raise ValueError("Percorso HTTP non valido. Esempio /status")

    @property
    def address(self):
        key = "|".join((self.kind, self.host, self.channel))
        return "NET-" + sha256(key.encode()).hexdigest()[:16].upper()

    def sample(self, obj, now):
        if not isinstance(obj, dict):
            raise ValueError("Atteso oggetto JSON")
        try:
            if self.kind == "Shelly RPC":
                t = obj["temperature:0"]["tC"]
                h = obj["humidity:0"]["rh"]
                power = obj.get("devicepower:0", {}).get("battery", {}).get("percent")
            elif self.kind == "Shelly H&T":
                if not obj["tmp"].get("is_valid", True) or not obj["hum"].get("is_valid", True):
                    raise ValueError
                t = obj["tmp"]["tC"]
                h = obj["hum"]["value"]
                power = obj.get("bat", {}).get("value")
            else:
                t = obj["temperature"]
                h = obj["humidity"]
                power = obj.get("battery")
            if isinstance(t, bool) or isinstance(h, bool):
                raise ValueError
            t, h = float(t), float(h)
            if not isfinite(t) or not -80 <= t <= 125 or not 0 <= h <= 100:
                raise ValueError
            stamp = int(obj.get("timestamp", now))
            if not now - 180 <= stamp <= now + 5:
                raise ValueError
            level = None
            if power is not None and 0 <= float(power) <= 100:
                level = 0 if float(power) < 15 else 1 if float(power) < 60 else 2
            return Sample(self.address, self.kind, stamp, round(t, 1), round(h), level, "Wi-Fi")
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            raise ValueError("Valori assenti, non validi o non recenti.") from exc

    def poll(self):
        conn = http.client.HTTPConnection(self.host, timeout=5)
        try:
            path = self.channel if self.kind == "HTTP JSON" else PATHS[self.kind]
            conn.request("GET", path, headers={"Accept": "application/json"})
            res = conn.getresponse()
            if res.status != 200:
                raise ValueError(f"HTTP {res.status}")
            content = res.read(65537)
            if len(content) > 65536:
                raise ValueError("Risposta troppo grande")
            return self.sample(json.loads(content), int(time()))
        finally:
            conn.close()


class Listener(Thread):
    def __init__(self, source, emit, status):
        super().__init__(name="Rete locale", daemon=True)
        self.source, self.emit, self.status = source, emit, status
        self.stop = Event()

    def deliver(self, sample):
        if not self.stop.is_set():
            self.emit(sample)
            self.status("Ricezione attiva")

    def mqtt(self):
        import paho.mqtt.client as mqtt

        src = self.source
        url = urlsplit("//" + src.host)
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.connect_timeout = 5

        def connected(client, userdata, flags, reason, properties):
            if reason.is_failure:
                self.status("Connessione rifiutata")
            else:
                client.subscribe(src.channel)
                self.status("In attesa di messaggi")

        def receive(client, userdata, msg):
            try:
                if len(msg.payload) > 65536:
                    raise ValueError
                obj = json.loads(msg.payload)
                if msg.retain and "timestamp" not in obj:
                    return
                self.deliver(src.sample(obj, int(time())))
            except (TypeError, ValueError):
                self.status("Messaggio MQTT non valido")

        client.on_connect = connected
        client.on_message = receive
        try:
            client.connect(url.hostname, url.port or 1883, keepalive=30)
            while not self.stop.is_set():
                if client.loop(timeout=1) != mqtt.MQTT_ERR_SUCCESS:
                    raise OSError("MQTT disconnesso")
        finally:
            client.disconnect()

    def run(self):
        while not self.stop.is_set():
            try:
                if self.source.kind == "MQTT":
                    self.mqtt()
                else:
                    self.deliver(self.source.poll())
            except (OSError, ValueError, TypeError, http.client.HTTPException):
                self.status("Non raggiungibile o dati non validi")
            self.stop.wait(self.source.seconds)
