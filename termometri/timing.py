"""Stima della fase del campionamento e ordinamento dei soli eventi simultanei."""

from bisect import bisect_right
from dataclasses import dataclass
from itertools import accumulate, groupby


@dataclass(frozen=True)
class Fit:
    accepted: bool = False
    offset: int = 0
    validation: int = 0
    matches: int = 0
    baseline: int = 0
    validation_best: int = 0
    changed: int = 0
    change_matches: int = 0
    change_baseline: int = 0


def fit_clock(requested, points, live, *, within_minute=False):
    """Confronta coppie esatte (decimi di grado, UR) con l'ultimo annuncio noto.

    Verifica anche ritardi maggiori di un minuto. La stima richiede conferma
    sui dati successivi, compresi i cambi di valore, e deve poi concordare
    con il minuto del registro. Non è una misura del tempo di volo Bluetooth.
    """
    if not live:
        return Fit()
    radius = 180
    times = [r[0] for r in live]
    rows = [
        (requested - 60 * i, t, h)
        for i, (t, h) in enumerate(points)
        if h <= 100 and times[0] + radius <= requested - 60 * i <= times[-1] - radius
    ]
    if len(rows) < 120:
        return Fit()

    def evaluate(part):
        # Una variazione dell'orario vale per l'intero intervallo fra due annunci.
        increments = [0] * (2 * radius + 2)
        for at, t, h in part:
            i = bisect_right(times, at - radius) - 1
            while i + 1 < len(times) and times[i] <= at + radius:
                if live[i][1:] == (t, h):
                    begin = max(-radius, times[i] - at)
                    stop = min(radius + 1, times[i + 1] - at, times[i] - at + 91)
                    if begin < stop:
                        increments[begin + radius] += 1
                        increments[stop + radius] -= 1
                i += 1
        scores = list(accumulate(increments))[:-1]
        top = max(scores)
        offsets = [i - radius for i, x in enumerate(scores) if x == top]
        return offsets[len(offsets) // 2], scores, offsets[-1] - offsets[0]

    split = len(rows) // 3
    recent, earlier = rows[:split], rows[split:]
    offset, train, spread = evaluate(earlier)
    best, test, _ = evaluate(recent)
    matches = test[radius + offset]
    baseline = test[radius]

    # Lunghi tratti piatti sono compatibili con più orari. Valutare a parte
    # gli istanti in cui almeno una delle due grandezze è cambiata.
    def transitions(part):
        return [a for a, b in zip(part, part[1:]) if a[0] - b[0] == 60 and a[1:] != b[1:]]

    changed = transitions(recent)
    _, moving, _ = evaluate(changed)
    support = moving[radius + offset]
    valid = (
        -radius < offset <= 0
        and len(changed) >= 12
        and len(transitions(earlier)) >= 24
        and support >= moving[radius]
        and support >= 0.6 * len(changed)
        and spread <= 10
        and abs(best - offset) <= 10
        and matches >= 0.65 * split
        and matches >= baseline
        and (max(train) > train[radius] or (within_minute and offset == 0))
        and max(train) >= 0.65 * len(earlier)
    )
    return Fit(valid, offset, split, matches, baseline, best, len(changed), support, moving[radius])


def order_curve(points):
    """Una sola curva. A parità di secondo minimizza i salti coi due vicini.

    Non sposta gli istanti, non aggiunge valori e non elimina inversioni reali.
    """
    result = []
    for at, events in groupby(points, key=lambda x: x[0]):
        group = list(dict.fromkeys(events))
        if len(group) == 2 and result:
            # Cerca solo il primo istante successivo al gruppo in esame.
            next_index = bisect_right(points, at, key=lambda x: x[0])
            if next_index < len(points):
                previous, following = result[-1], points[next_index]
                if max(at - previous[0], following[0] - at) <= 180:

                    def distance(x, y):
                        return abs(x[1] - y[1]) * 10 + abs(x[2] - y[2])

                    a, b = group
                    if distance(previous, b) + distance(a, following) < distance(
                        previous, a
                    ) + distance(b, following):
                        group.reverse()
        result.extend(group)
    return result
