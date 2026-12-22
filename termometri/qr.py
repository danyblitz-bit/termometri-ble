"""Lettura di codici Bluetooth da immagini e fotocamera. Non apre URL."""

import re
from threading import Event, Thread


def address(text):
    text = text.strip().upper()
    if re.fullmatch(r"[0-9A-F]{12}", text):
        text = ":".join(text[i : i + 2] for i in range(0, 12, 2))
    match = re.match(r"^(?:[0-9A-F]{2}:){5}[0-9A-F]{2}", text)
    if not match or match[0] in ("00:00:00:00:00:00", "FF:FF:FF:FF:FF:FF"):
        raise ValueError("Il QR non contiene un indirizzo Bluetooth TempPro.")
    return match[0]


def image(pixels):
    import cv2

    if pixels is None:
        raise ValueError("Immagine non leggibile.")
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(pixels)
    if not text:
        raise ValueError("Nessun QR leggibile. Prova con una foto più nitida.")
    return address(text)


def read_file(path):
    import numpy as np
    import cv2

    try:
        return image(cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR))
    except cv2.error as exc:
        raise ValueError("Impossibile leggere l’immagine.") from exc


class Camera(Thread):
    def __init__(self, frame, result):
        super().__init__(daemon=True, name="QR")
        self.frame = frame
        self.result = result
        self.stop = Event()

    def run(self):
        camera = None
        try:
            import cv2
            from PySide6.QtGui import QImage

            camera = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not camera.isOpened():
                raise OSError("Fotocamera non disponibile. Puoi usare una foto.")
            detector = cv2.QRCodeDetector()
            while not self.stop.wait(0.07):
                ok, bgr = camera.read()
                if not ok:
                    raise OSError("Fotocamera non disponibile.")
                h, w = bgr.shape[:2]
                self.frame(QImage(bgr.data, w, h, bgr.strides[0], QImage.Format_BGR888).copy())
                text, _, _ = detector.detectAndDecode(bgr)
                if text:
                    self.result(address(text), "")
                    break
        except Exception as exc:
            self.result("", str(exc))
        finally:
            if camera is not None:
                camera.release()
