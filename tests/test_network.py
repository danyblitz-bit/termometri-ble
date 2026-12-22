import json
from unittest import TestCase


class ConnectionTests(TestCase):
    def test_local_http_listener(self):
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from queue import Queue
        from threading import Thread
        from termometri.wireless import Listener, Source

        class Fake(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path != "/rpc/Shelly.GetStatus":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"temperature:0":{"tC":21.4},"humidity:0":{"rh":60}}')

            def log_message(self, *args):
                pass

        with HTTPServer(("127.0.0.1", 0), Fake) as server:
            server.timeout = 4
            mock = Thread(target=server.handle_request, daemon=True)
            mock.start()
            source = Source("Test", "Shelly RPC", f"127.0.0.1:{server.server_port}")
            q = Queue()
            listener = Listener(source, q.put, lambda status: None)
            listener.start()
            try:
                self.assertEqual(q.get(timeout=5).celsius, 21.4)
            finally:
                listener.stop.set()
                listener.join(timeout=3)
                mock.join(timeout=5)
        self.assertFalse(listener.is_alive())

    def test_local_mqtt_subscription_receives_live_only(self):
        from socketserver import BaseRequestHandler, TCPServer
        from queue import Queue
        from threading import Thread
        from termometri.wireless import Listener, Source

        class Broker(BaseRequestHandler):
            def handle(self):
                self.request.settimeout(4)
                stream = self.request.makefile("rb")
                with stream:

                    def packet():
                        op, size = stream.read(2)
                        return op, stream.read(size)

                    if packet()[0] != 16:
                        return
                    self.request.sendall(bytes.fromhex("20020000"))
                    op, sub = packet()
                    if op != 130 or sub[4:-1] != b"casa/test":
                        return
                    self.request.sendall(b"\x90\x03" + sub[:2] + b"\x00")
                    for prefix, temp in ((49, 19), (48, 24)):
                        data = (
                            sub[2:-1] + json.dumps({"temperature": temp, "humidity": 54}).encode()
                        )
                        self.request.sendall(bytes([prefix, len(data)]) + data)
                    stream.read(2)

        with TCPServer(("127.0.0.1", 0), Broker) as server:
            server.timeout = 4
            mock = Thread(target=server.handle_request, daemon=True)
            mock.start()
            source = Source("Test", "MQTT", f"127.0.0.1:{server.server_address[1]}", "casa/test")
            q = Queue()
            listener = Listener(source, q.put, lambda status: None)
            listener.start()
            try:
                self.assertEqual(q.get(timeout=5).celsius, 24)
            finally:
                listener.stop.set()
                listener.join(timeout=3)
                mock.join(timeout=5)
        self.assertFalse(listener.is_alive())

    def test_cannot_use_nonlocal_or_ambiguous_network_destinations(self):
        from termometri.wireless import Source

        for host in ("@127.0.0.1", "127.0.0.1:", "127.0.0.1:8080\n", "127.0.0.1#"):
            with self.subTest(host=host), self.assertRaises(ValueError):
                Source("Test", "HTTP JSON", host, "/status")

    def test_camera_and_file_qr(self):
        from termometri import qr
        import cv2

        expected = "AB:CD:00:11:22:33"
        img = cv2.QRCodeEncoder_create().encode(expected)
        img = cv2.resize(img, (350, 350), interpolation=cv2.INTER_NEAREST)
        self.assertEqual(qr.image(img), expected)
        self.assertEqual(qr.address(expected.lower() + ";TP351S"), expected)
        with self.assertRaises(ValueError):
            qr.address("https://example.com/")
        with self.assertRaises(ValueError):
            qr.address("00:00:00:00:00:00")

    def test_shelly_and_generic(self):
        from termometri import wireless as w

        a = w.Source("Camera", "Shelly RPC", "192.168.1.2")
        actual = a.sample({"temperature:0": {"tC": 19.2}, "humidity:0": {"rh": 43.6}}, 200)
        self.assertEqual((actual.celsius, actual.humidity), (19.2, 44))
        self.assertEqual(actual.rssi, "Wi-Fi")
        self.assertTrue(a.address.startswith("NET-"))
        mqtt = w.Source("Balcone", "MQTT", "192.168.1.2", "zigbee2mqtt/th")
        sample = mqtt.sample({"temperature": 16.8, "humidity": 77, "battery": 40}, 300)
        self.assertEqual((sample.celsius, sample.humidity), (16.8, 77))
        for bad in [
            {"temperature": 16.8},
            {"temperature": "nan", "humidity": 40},
            {"temperature": 1, "humidity": 101},
        ]:
            with self.assertRaises(ValueError):
                mqtt.sample(bad, 300)
        for host in ("8.8.8.8", "169.254.169.254", "user:pwd@localhost", "http://example.org"):
            with self.assertRaises(ValueError):
                w.Source("Device", "Shelly RPC", host)
