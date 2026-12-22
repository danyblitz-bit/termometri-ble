"""Esportazione dello storico locale e consegna SMTP esplicita, senza credenziali su disco."""

from dataclasses import dataclass
from datetime import datetime
import csv
from email.message import EmailMessage
from email.utils import parseaddr
from itertools import groupby
import smtplib
import ssl
import re
from .protocol import number

STEPS = (1, 5, 15, 30, 60, 120, 240, 360, 480, 720, 1440)


@dataclass(frozen=True)
class Options:
    keys: tuple[str, ...]
    start: int
    end: int
    step: int = 1
    temppro: bool = False
    fahrenheit: bool = False

    @property
    def bundled(self):
        return self.temppro and len(self.keys) > 1


def safe_name(name):
    if name.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + name
    return name


def export(archive, options, path):
    if (
        not options.keys
        or options.start > options.end
        or options.step not in STEPS
        or len(set(options.keys)) != len(options.keys)
    ):
        raise ValueError("Selezione o intervallo non validi.")
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=";")
        count = 0
        if options.step > 1:
            writer.writerow(
                (
                    "Nome",
                    "Modello",
                    "Codice",
                    "Inizio",
                    "Fine",
                    "Minuti",
                    "Media °C",
                    "Min °C",
                    "Max °C",
                    "Media %",
                    "Min %",
                    "Max %",
                )
            )
        for index, key in enumerate(options.keys):
            title = safe_name(archive.settings(key).alias or archive.last[key].model)
            if options.step == 1:
                for i, row in enumerate(archive.export_rows(key, options.start, options.end)):
                    if i == 0:
                        if index == 0:
                            writer.writerow(("Nome", *row))
                        continue
                    writer.writerow((title, *row))
                    count += 1
                continue
            fields = "address,at,celsius,humidity,t_min,t_max,h_min,h_max"
            points = archive._rows(archive.visible_periods(key), options.start, options.end, fields)
            anchor = options.start // 60 * 60

            def grouping(row):
                return row[0], (row[1] - anchor) // (options.step * 60)

            for (addr, _), group in groupby(points, key=grouping):
                items = list(group)
                s = archive.last[addr]
                n = len(items)

                def stamp(at):
                    return datetime.fromtimestamp(at).astimezone().isoformat()

                writer.writerow(
                    (
                        title,
                        s.model,
                        s.code,
                        stamp(items[0][1]),
                        stamp(items[-1][1]),
                        n,
                        number(sum(r[2] for r in items) / n),
                        number(min(r[4] for r in items)),
                        number(max(r[5] for r in items)),
                        number(sum(r[3] for r in items) / n),
                        min(r[6] for r in items),
                        max(r[7] for r in items),
                    )
                )
                count += 1
        return count


def sensor_csv(archive, key, options, target):
    """Un campione reale per intervallo con le quattro colonne dell'app TempPro."""
    with open(target, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow([f"Timestamp for sample frequency every {options.step} min"])
        writer.writerow(
            (
                "Date",
                "Time",
                "Temperature_Fahrenheit" if options.fahrenheit else "Temperature_Celsius",
                "Relative_Humidity(%)",
            )
        )
        count = 0
        group = None
        for at, temp, hum in archive._rows(
            archive.visible_periods(key), options.start, options.end, "at,celsius,humidity"
        ):
            bucket = (at - options.start) // (60 * options.step)
            if bucket == group:
                continue
            group = bucket
            dt = datetime.fromtimestamp(at)
            if options.fahrenheit:
                temp = temp * 1.8 + 32
            writer.writerow((dt.strftime("%d-%m-%Y"), dt.strftime("%H:%M"), f"{temp:.1f}", hum))
            count += 1
        return count


def message(sender, recipient, payload, extra=()):
    for value in (sender, recipient):
        if parseaddr(value)[1] != value or not re.fullmatch(r"[^\s,;<>@]+@[^\s,;<>@]+", value):
            raise ValueError("Controlla gli indirizzi email.")
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = "Registro termometri"
    msg.set_content("In allegato trovi le misurazioni selezionate in formato CSV.")
    if payload is not None:
        msg.add_attachment(payload, maintype="text", subtype="csv", filename="Termometri.csv")
    for filename, content in extra:
        msg.add_attachment(content, maintype="text", subtype="csv", filename=filename)
    return msg


def send(msg, host, port, username, password, implicit):
    if not host or not (1 <= port <= 65535) or not username or not password:
        raise ValueError("Completa i parametri del server di posta.")
    context = ssl.create_default_context()
    session = (
        smtplib.SMTP_SSL(host, port, context=context, timeout=25)
        if implicit
        else smtplib.SMTP(host, port, timeout=25)
    )
    with session as client:
        if not implicit:
            client.ehlo()
            client.starttls(context=context)
            client.ehlo()
        client.login(username, password)
        if client.send_message(msg):
            raise ValueError("Il server non ha accettato il destinatario.")
