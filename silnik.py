"""Silnik generatora map: szum Perlina, filtry CPS i kolorowanie. Nie zależy od GUI.

Wszystkie odległości (skala, sigmy) podawane są w pikselach mapy odniesienia
o szerokości 1024, więc zmiana rozdzielczości nie zmienia wyglądu świata.
"""
import heapq

import numpy as np
from numba import njit, prange
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, label
from scipy.signal.windows import tukey

SZER_ODN = 1024

DOMYSLNE = {
    # szum
    "ziarno": 2, "skala": 100.0, "oktawy": 10, "persystencja": 0.5, "lakunarnosc": 2.0,
    "potega": 1.0, "szerokosc": 1024,
    # klimat i wygląd
    "poziom_morza": 0.40, "zimno_szer": 0.6, "zimno_wys": 0.5,
    "cieniowanie": True,
    # erozja i rzeki
    "eroz_wl": False, "eroz_sila": 0.5, "eroz_czas": 20, "eroz_zbocza": 0.3,
    "rzeki_wl": False, "rzeki_gest": 0.6, "rzeki_szer": 1.0,
    # okno (kształt lądu)
    "okno_wl": False, "okno_typ": "Hann (wyspa)", "okno_alfa": 0.7,
    # archipelag: odjęcie składowej wolnozmiennej
    "arch_wl": False, "arch_sigma": 60.0, "arch_sila": 0.5,
    # filtr Gaussa dla pasma wysokości
    "gauss_wl": False, "gauss_od": 0.35, "gauss_do": 0.45, "gauss_sx": 10.0, "gauss_sy": 60.0,
    # płaskowyż
    "plask_wl": False, "plask_x": 0.5, "plask_y": 0.5, "plask_sx": 200.0, "plask_sy": 100.0,
    "plask_wys": 0.6,
    # filtr pasmowoprzepustowy FFT
    "fft_wl": False, "fft_od": 0.01, "fft_do": 0.05, "fft_sila": 1.0,
}
OKNA = ("Hann (wyspa)", "Hann (jezioro)", "Tukey (wyspa)")

# ---------------------------------------------------------------- szum Perlina
# tablica z modułu C biblioteki `noise` (jej pythonowa kopia w noise.perlin ma kilka innych wartości)
_perm = np.array([
    151, 160, 137, 91, 90, 15, 131, 13, 201, 95, 96, 53, 194, 233, 7, 225,
    140, 36, 103, 30, 69, 142, 8, 99, 37, 240, 21, 10, 23, 190, 6, 148,
    247, 120, 234, 75, 0, 26, 197, 62, 94, 252, 219, 203, 117, 35, 11, 32,
    57, 177, 33, 88, 237, 149, 56, 87, 174, 20, 125, 136, 171, 168, 68, 175,
    74, 165, 71, 134, 139, 48, 27, 166, 77, 146, 158, 231, 83, 111, 229, 122,
    60, 211, 133, 230, 220, 105, 92, 41, 55, 46, 245, 40, 244, 102, 143, 54,
    65, 25, 63, 161, 1, 216, 80, 73, 209, 76, 132, 187, 208, 89, 18, 169,
    200, 196, 135, 130, 116, 188, 159, 86, 164, 100, 109, 198, 173, 186, 3, 64,
    52, 217, 226, 250, 124, 123, 5, 202, 38, 147, 118, 126, 255, 82, 85, 212,
    207, 206, 59, 227, 47, 16, 58, 17, 182, 189, 28, 42, 223, 183, 170, 213,
    119, 248, 152, 2, 44, 154, 163, 70, 221, 153, 101, 155, 167, 43, 172, 9,
    129, 22, 39, 253, 19, 98, 108, 110, 79, 113, 224, 232, 178, 185, 112, 104,
    218, 246, 97, 228, 251, 34, 242, 193, 238, 210, 144, 12, 191, 179, 162, 241,
    81, 51, 145, 235, 249, 14, 239, 107, 49, 192, 214, 31, 181, 199, 106, 157,
    184, 84, 204, 176, 115, 121, 50, 45, 127, 4, 150, 254, 138, 236, 205, 93,
    222, 114, 67, 29, 24, 72, 243, 141, 128, 195, 78, 66, 215, 61, 156, 180,
], dtype=np.int64)
PERM = np.concatenate([_perm, _perm, _perm])
GRAD = np.array([(1, 1), (-1, 1), (1, -1), (-1, -1), (1, 0), (-1, 0), (1, 0), (-1, 0),
                 (0, 1), (0, -1), (0, 1), (0, -1), (1, 0), (-1, 0), (0, -1), (0, 1)],
                dtype=np.float64)


@njit(cache=True)
def _perlin(x, y, base, P, G):
    fi, fj = np.floor(x), np.floor(y)
    i, j = int(fi), int(fj)
    x -= fi
    y -= fj
    a, b = (i & 255) + base, ((i + 1) & 255) + base
    c, d = (j & 255) + base, ((j + 1) & 255) + base
    u = x * x * x * (x * (x * 6 - 15) + 10)
    v = y * y * y * (y * (y * 6 - 15) + 10)
    g00, g01 = P[P[P[a] + c]] & 15, P[P[P[a] + d]] & 15
    g10, g11 = P[P[P[b] + c]] & 15, P[P[P[b] + d]] & 15
    n00 = x * G[g00, 0] + y * G[g00, 1]
    n10 = (x - 1) * G[g10, 0] + y * G[g10, 1]
    n01 = x * G[g01, 0] + (y - 1) * G[g01, 1]
    n11 = (x - 1) * G[g11, 0] + (y - 1) * G[g11, 1]
    dol = n00 + u * (n10 - n00)
    return dol + v * (n01 + u * (n11 - n01) - dol)


@njit(cache=True, parallel=True)
def _fbm(w, h, krok, x0, y0, oktawy, pers, lak, base, P, G):
    out = np.empty((h, w))
    for r in prange(h):
        for k in range(w):
            f, amp, suma, norma = 1.0, 1.0, 0.0, 0.0
            for _ in range(oktawy):
                suma += amp * _perlin((k * krok + x0) * f, (r * krok + y0) * f, base, P, G)
                norma += amp
                f *= lak
                amp *= pers
            out[r, k] = suma / norma
    return out


def szum(p):
    """Znormalizowana do [0, 1] mapa wysokości, jeszcze bez filtrów."""
    w = int(p["szerokosc"])
    ziarno = int(p["ziarno"])
    # Małe ziarna dają te same mapy co biblioteka `noise`. Dla większych ona sama czyta pamięć
    # za końcem swojej tablicy, więc tu tablica się zawija. Od 256 ziarno przesuwa też okno szumu.
    x0, y0 = (0.0, 0.0) if ziarno < 256 else np.random.default_rng(ziarno).uniform(0, 200, 2)
    m = _fbm(w, w // 2, SZER_ODN / w / p["skala"], x0, y0, int(p["oktawy"]),
             p["persystencja"], p["lakunarnosc"], ziarno % 256, PERM, GRAD)
    return (m - m.min()) / max(m.max() - m.min(), 1e-12)


# --------------------------------------------------------------------- filtry
def pasmo_fft(m, od, do):
    """Idealny filtr pasmowoprzepustowy; od/do w cyklach na piksel."""
    fy = np.fft.fftfreq(m.shape[0])[:, None]
    fx = np.fft.rfftfreq(m.shape[1])[None, :]
    d = np.hypot(fx, fy)
    return np.fft.irfft2(np.fft.rfft2(m) * ((d >= od) & (d <= do)), s=m.shape)


def filtruj(m, p):
    h, w = m.shape
    s = w / SZER_ODN
    m = m ** p["potega"]
    if p["okno_wl"]:
        if p["okno_typ"].startswith("Tukey"):
            m = m * np.outer(tukey(h, p["okno_alfa"]), tukey(w, p["okno_alfa"]))
        else:
            okno = np.outer(np.hanning(h), np.hanning(w))
            m = m * (1 - okno if "jezioro" in p["okno_typ"] else okno)
    if p["arch_wl"]:
        m = np.clip(m - p["arch_sila"] * gaussian_filter(m, p["arch_sigma"] * s), 0, 1)
    if p["gauss_wl"]:
        maska = (m >= p["gauss_od"]) & (m < p["gauss_do"])
        m = np.where(maska, gaussian_filter(m, (p["gauss_sy"] * s, p["gauss_sx"] * s)), m)
    if p["plask_wl"]:
        y, x = np.ogrid[:h, :w]
        maska = np.exp(-(((y - p["plask_y"] * h) / (p["plask_sy"] * s)) ** 2
                         + ((x - p["plask_x"] * w) / (p["plask_sx"] * s)) ** 2))
        m = (1 - maska) * m + maska * p["plask_wys"]
    if p["fft_wl"]:
        warstwa = pasmo_fft(m, p["fft_od"] / s, p["fft_do"] / s)
        zakres = np.ptp(warstwa)
        warstwa = (warstwa - warstwa.min()) / zakres if zakres > 1e-5 else np.zeros_like(m)
        maska = np.zeros_like(m)
        maska[h // 4:3 * h // 4, w // 4:3 * w // 4] = p["fft_sila"]
        maska = gaussian_filter(maska, 40 * s)
        m = m * (1 - maska) + (0.4 + 0.2 * (warstwa - 0.5)) * maska
    return np.clip(m, 0, 1)


# ------------------------------------------------------------- erozja i rzeki
# Spływ wody liczony jest zawsze na siatce 512 x 256, a wynik przenoszony na pełną
# rozdzielczość. Dzięki temu rzeki płyną tak samo na każdej wielkości mapy.
SIATKA = 512


@njit(cache=True)
def _splyw(h, morze):
    """Dokąd spływa woda z każdej komórki.

    Zwraca: odbiorcę każdej komórki, kolejność od ujść w górę, wielkość zlewni
    i teren z zalanymi zagłębieniami (metoda priority-flood).
    """
    H, W = h.shape
    n = H * W
    z = h.ravel()
    zalany = np.empty(n)
    byl = np.zeros(n, np.bool_)
    rec = np.arange(n)
    kolej = np.empty(n, np.int64)
    kopiec = [(0.0, 0)]
    kopiec.pop()
    for c in range(n):
        y, x = c // W, c % W
        if z[c] < morze or y == 0 or x == 0 or y == H - 1 or x == W - 1:   # ujścia: morze i brzeg mapy
            zalany[c] = max(z[c], morze)
            byl[c] = True
            heapq.heappush(kopiec, (zalany[c], c))
    k = 0
    while kopiec:
        poziom, c = heapq.heappop(kopiec)
        kolej[k] = c
        k += 1
        y, x = c // W, c % W
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W:
                    s = yy * W + xx
                    if not byl[s]:
                        byl[s] = True
                        zalany[s] = max(z[s], poziom + 1e-7)
                        heapq.heappush(kopiec, (zalany[s], s))
    for y in range(1, H - 1):                       # odbiorca = sąsiad o największym spadku
        for x in range(1, W - 1):
            c = y * W + x
            if z[c] < morze:
                continue
            naj = 0.0
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dy or dx:
                        s = c + dy * W + dx
                        spad = (zalany[c] - zalany[s]) / np.sqrt(float(dy * dy + dx * dx))
                        if spad > naj:
                            naj, rec[c] = spad, s
    pole = np.ones(n)
    for i in range(n - 1, -1, -1):
        c = kolej[i]
        if rec[c] != c:
            pole[rec[c]] += pole[c]
    return rec, kolej, pole, zalany


@njit(cache=True)
def _eroduj(h, morze, sila, zbocza, kroki):
    """Erozja rzeczna (stream power, schemat niejawny) i osuwanie się zboczy (dyfuzja)."""
    H, W = h.shape
    h = h.copy()
    for _ in range(kroki):
        rec, kolej, pole, _z = _splyw(h, morze)
        z = h.ravel()
        for c in kolej:
            r = rec[c]
            if r == c:
                continue
            baza = max(z[r], morze)                 # rzeka nie wcina się poniżej morza
            if z[c] > baza:
                d = abs(r - c)
                f = sila * np.sqrt(pole[c]) / (1.0 if d == 1 or d == W else 1.4142135623730951)
                z[c] = (z[c] + f * baza) / (1 + f)
        stare = np.maximum(h, morze)
        for y in range(1, H - 1):
            for x in range(1, W - 1):
                if h[y, x] >= morze:
                    sr = (stare[y - 1, x] + stare[y + 1, x] + stare[y, x - 1] + stare[y, x + 1]) / 4
                    h[y, x] += zbocza * (sr - stare[y, x])
        for y in range(H):                          # brzeg mapy obniża się razem z sąsiadem
            for x in range(W):
                if (y == 0 or x == 0 or y == H - 1 or x == W - 1) and h[y, x] >= morze:
                    obok = h[min(max(y, 1), H - 2), min(max(x, 1), W - 2)]
                    h[y, x] = min(h[y, x], max(obok, morze))
    return h


@njit(cache=True)
def _wygladz_bieg(rec, pole, prog, W, razy):
    """Współrzędne koryt po zaokrągleniu schodków siatki."""
    n = len(rec)
    dopl = np.full(n, -1)                           # główny dopływ każdej komórki
    for c in range(n):
        r = rec[c]
        if r != c and pole[c] >= prog and (dopl[r] < 0 or pole[c] > pole[dopl[r]]):
            dopl[r] = c
    x = np.array([float(c % W) for c in range(n)])
    y = np.array([float(c // W) for c in range(n)])
    for _ in range(razy):
        x0, y0 = x.copy(), y.copy()
        for c in range(n):
            r, g = rec[c], dopl[c]
            if r != c and g >= 0 and pole[c] >= prog:
                x[c] = (2 * x0[c] + x0[r] + x0[g]) / 4
                y[c] = (2 * y0[c] + y0[r] + y0[g]) / 4
    return x, y


def _powieksz(a, w):
    """Interpolacja liniowa z siatki spływu do szerokości w."""
    if w == a.shape[1]:
        return a
    for os in (0, 1):
        n = a.shape[os]
        t = np.arange(n * w // SIATKA) * SIATKA / w
        i = np.minimum(t.astype(int), n - 1)
        u = (t - i).reshape((-1, 1) if os == 0 else (1, -1))
        a = np.take(a, i, os) * (1 - u) + np.take(a, np.minimum(i + 1, n - 1), os) * u
    return a


def eroduj(m, p):
    morze, w = p["poziom_morza"], m.shape[1]
    maly = m[::w // SIATKA, ::w // SIATKA].copy()
    po = _eroduj(maly, morze, 0.08 * p["eroz_sila"], 0.15 * p["eroz_zbocza"], int(p["eroz_czas"]))
    wynik = m + _powieksz(po - maly, w)
    return np.where(m >= morze, np.clip(wynik, morze, 1), m)   # linia brzegowa zostaje


def wody(m, splyw, p):
    """Maski rzek i jezior w rozdzielczości mapy."""
    maly, (rec, _, pole, zalany) = splyw
    morze, w = p["poziom_morza"], m.shape[1]
    s = w / SIATKA
    prog = 3000 * 0.01 ** p["rzeki_gest"]           # najmniejsza zlewnia, która daje rzekę
    x, y = _wygladz_bieg(rec, pole, prog, SIATKA, 3)
    obraz = Image.new("L", (w, w // 2))
    rys = ImageDraw.Draw(obraz)
    for c in np.flatnonzero((pole >= prog) & (maly.ravel() >= morze) & (rec != np.arange(len(rec)))):
        r = rec[c]
        szer = p["rzeki_szer"] * s * min(0.5 + 0.022 * pole[c] ** 0.5, 2.5)
        rys.line([(x[c] * s, y[c] * s), (x[r] * s, y[r] * s)], fill=255, width=max(1, round(szer)))
    glebia = np.where(maly >= morze, zalany.reshape(maly.shape) - maly, 0)
    nr, _ = label(glebia > 0.004)
    duze = np.bincount(nr.ravel()) >= 15            # drobnych kałuż nie pokazujemy
    duze[0] = False
    jeziora = _powieksz(np.where(duze[nr], glebia, 0), w) > 0.004
    lad = m >= morze
    return (np.asarray(obraz) > 0) & lad, jeziora & lad


# ----------------------------------------------------------------- kolorowanie
TERENY = [("głęboki ocean", (0, 0, .5)), ("ocean", (0, 0, .8)), ("plaża", (.9, .8, .6)),
          ("nizina", (.1, .7, .1)), ("las", (.1, .5, .1)), ("niskie góry", (.4, .4, .4)),
          ("wysokie góry", (.3, .3, .3)), ("śnieg", (1, 1, 1)),
          ("rzeka", (.12, .38, .85)), ("jezioro", (.1, .3, .75))]
PALETA = np.array([k for _, k in TERENY])
SNIEG, RZEKA, JEZIORO = 7, 8, 9
PROG_SNIEGU = 0.7    # stały: liczy się tylko stosunek obu chłodów do progu


def klasyfikuj(m, p):
    """Indeks terenu (patrz TERENY) dla każdego piksela."""
    morze = p["poziom_morza"]
    # progi z pierwotnej wersji (morze = 0.4), przeskalowane do wybranego poziomu morza
    progi = [morze * .35 / .4] + [morze + (t - .4) / .6 * (1 - morze) for t in (.4, .45, .55, .65, .75)]
    teren = np.digitize(m, progi)
    if p["eroz_wl"]:                                # nisko położone doliny to nie plaże
        plaza = teren == 2
        plaza &= distance_transform_edt(m >= morze) > 3.5 * m.shape[1] / SZER_ODN
        teren[plaza] = 3
    h = m.shape[0]
    szer = np.abs(2 * np.arange(h) / h - 1)[:, None]
    zimno = p["zimno_szer"] * szer + p["zimno_wys"] * m ** 2
    teren[(zimno > PROG_SNIEGU) & (m >= morze)] = SNIEG
    return teren


def koloruj(m, teren, p):
    """Obraz RGB uint8."""
    rgb = PALETA[teren]
    if p["cieniowanie"]:
        s = m.shape[1] / SZER_ODN
        gy, gx = np.gradient(gaussian_filter(m, 0.8 * s))
        cien = np.clip(1 - 14 * s * (gx + gy), 0.6, 1.35)
        rgb = rgb * np.where((teren < 2) | (teren > SNIEG), 1.0, cien)[..., None]
    return (np.clip(rgb, 0, 1) * 255).astype(np.uint8)


class Generator:
    """Liczy mapę, pamiętając ostatni szum: ruszanie filtrami nie generuje go od nowa."""
    KLUCZE = ("ziarno", "skala", "oktawy", "persystencja", "lakunarnosc", "szerokosc")

    # zmiana tych parametrów nie wymaga ponownego liczenia erozji
    WYGLAD = ("zimno_szer", "zimno_wys", "cieniowanie", "rzeki_gest", "rzeki_szer", "rzeki_wl")

    def __init__(self):
        self._klucz = self._szum = self._klucz_t = self._teren = self._splyw = None

    def licz(self, p):
        klucz = tuple(p[k] for k in self.KLUCZE)
        if klucz != self._klucz:
            self._szum, self._klucz = szum(p), klucz
        klucz = tuple(v for k, v in p.items() if k not in self.WYGLAD)
        if klucz != self._klucz_t:
            m = filtruj(self._szum, p)
            self._teren, self._splyw, self._klucz_t = eroduj(m, p) if p["eroz_wl"] else m, None, klucz
        m = self._teren
        teren = klasyfikuj(m, p)
        if p["rzeki_wl"]:
            if self._splyw is None:
                k = m.shape[1] // SIATKA
                maly = m[::k, ::k].copy()
                self._splyw = maly, _splyw(maly, p["poziom_morza"])
            rzeki, jeziora = wody(m, self._splyw, p)
            teren[rzeki] = RZEKA
            teren[jeziora] = JEZIORO
        return {"przed": self._szum, "wys": m, "teren": teren, "rgb": koloruj(m, teren, p), "p": p}


def widmo_radialne(m, n=80):
    """Średnia moc widma w funkcji częstotliwości (cykle/piksel)."""
    moc = np.abs(np.fft.rfft2(m - m.mean())) ** 2
    d = np.hypot(np.fft.rfftfreq(m.shape[1])[None, :], np.fft.fftfreq(m.shape[0])[:, None])
    kraw = np.geomspace(1 / m.shape[1], 0.5, n + 1)
    suma, _ = np.histogram(d, kraw, weights=moc)
    ile, _ = np.histogram(d, kraw)
    ok = ile > 0
    return np.sqrt(kraw[1:] * kraw[:-1])[ok], suma[ok] / ile[ok]
