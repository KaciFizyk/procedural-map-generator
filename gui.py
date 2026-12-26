"""Generator map świata: okno aplikacji. Uruchomienie: python gui.py"""
import ctypes
import json
import queue
import random
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from types import SimpleNamespace

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image, ImageTk

import silnik

TLO, PANEL, POLE, TEKST, SZARY, AKCENT = "#14181f", "#1c222c", "#2a323f", "#e6eaf0", "#93a0b3", "#4da3ff"

# (klucz, etykieta, min, max, krok)
SZUM = [("skala", "Skala", 20, 400, 1), ("oktawy", "Oktawy", 1, 12, 1),
        ("persystencja", "Persystencja", .2, .9, .01), ("lakunarnosc", "Lakunarność", 1.5, 3.5, .05),
        ("potega", "Potęga (nieliniowość)", .3, 3, .05)]
KLIMAT = [("poziom_morza", "Poziom morza", .05, .9, .01), ("zimno_szer", "Śnieg na biegunach", 0, 1.5, .01),
          ("zimno_wys", "Śnieg w górach", 0, 1.5, .01)]
WODA = [
    ("eroz_wl", "Erozja", [
        ("eroz_sila", "Siła", .05, 1, .01), ("eroz_czas", "Czas", 1, 60, 1),
        ("eroz_zbocza", "Łagodność zboczy", 0, 1, .01)]),
    ("rzeki_wl", "Rzeki i jeziora", [
        ("rzeki_gest", "Gęstość rzek", 0, 1, .01), ("rzeki_szer", "Szerokość rzek", .5, 3, .1)]),
]
FILTRY = [
    ("okno_wl", "Okno: wyspa / jezioro", [("okno_alfa", "Alfa (tylko Tukey)", 0, 1, .01)]),
    ("arch_wl", "Archipelag", [("arch_sigma", "Sigma", 5, 150, 1), ("arch_sila", "Siła", 0, 1, .01)]),
    ("gauss_wl", "Gauss dla pasma wysokości", [
        ("gauss_od", "Wysokość od", 0, 1, .01), ("gauss_do", "Wysokość do", 0, 1, .01),
        ("gauss_sx", "Sigma X", 0, 100, 1), ("gauss_sy", "Sigma Y", 0, 100, 1)]),
    ("plask_wl", "Płaskowyż (klik na mapie = środek)", [
        ("plask_x", "Położenie X", 0, 1, .01), ("plask_y", "Położenie Y", 0, 1, .01),
        ("plask_sx", "Rozmiar X", 10, 500, 5), ("plask_sy", "Rozmiar Y", 10, 300, 5),
        ("plask_wys", "Wysokość", 0, 1, .01)]),
    ("fft_wl", "Pasmo FFT (środek mapy)", [
        ("fft_od", "Częstotliwość od", 0, .1, .001), ("fft_do", "Częstotliwość do", .005, .3, .001),
        ("fft_sila", "Siła", 0, 1, .01)]),
]
ZAKRESY = {s[0]: s[2:] for s in SZUM + KLIMAT + [x for f in WODA + FILTRY for x in f[2]]}
OPISY = {
    "ziarno": "Numer świata: to samo ziarno i ustawienia dają zawsze tę samą mapę.",
    "losuj": "Losuje nowy świat, zostawiając pozostałe ustawienia.",
    "szerokosc": "Liczba pikseli. Świat zostaje ten sam, zmienia się ostrość i czas liczenia.",
    "skala": "Wielkość lądów i mórz. Więcej = większe kontynenty.",
    "oktawy": "Liczba warstw szumu. Więcej = drobniejsze szczegóły.",
    "persystencja": "Siła drobnych warstw. Więcej = bardziej chropowaty teren.",
    "lakunarnosc": "O ile drobniejsza jest każda kolejna warstwa szumu.",
    "potega": "Powyżej 1 obniża teren (więcej morza), poniżej 1 podnosi (więcej gór).",
    "poziom_morza": "Wszystko poniżej tej wysokości jest wodą.",
    "zimno_szer": "Ile śniegu przybywa ku górnej i dolnej krawędzi mapy.",
    "zimno_wys": "Ile śniegu przybywa wraz z wysokością.",
    "cieniowanie": "Światłocień na zboczach. Zmienia tylko wygląd mapy.",
    "eroz_wl": "Spływająca woda żłobi w lądzie doliny. Liczy się ok. sekundy.",
    "eroz_sila": "Jak mocno woda wcina się w teren.",
    "eroz_czas": "Liczba kroków erozji. Więcej = starszy, bardziej zniszczony teren i dłuższe liczenie.",
    "eroz_zbocza": "Jak bardzo osuwają się zbocza. 0 = ostre wąwozy, 1 = łagodne doliny.",
    "rzeki_wl": "Rysuje rzeki tam, gdzie zbiera się woda, i jeziora w zagłębieniach.",
    "rzeki_gest": "Więcej = widać też małe dopływy.",
    "rzeki_szer": "Grubość rysowanych rzek. Duże rzeki są zawsze szersze od małych.",
    "okno_wl": "Mnoży mapę przez funkcję okna: powstaje wyspa albo jezioro.",
    "okno_typ": "Hann (wyspa) obniża brzegi, Hann (jezioro) środek, Tukey zostawia szerszy środek.",
    "okno_alfa": "Szerokość opadania okna Tukeya: 0 = brak efektu, 1 = jak Hann.",
    "arch_wl": "Odejmuje rozmytą kopię mapy, więc duże lądy rozpadają się na wyspy.",
    "arch_sigma": "Stopień rozmycia odejmowanej kopii.",
    "arch_sila": "Jak dużo rozmytej kopii odjąć.",
    "gauss_wl": "Wygładza tylko teren o wysokości z wybranego przedziału.",
    "gauss_od": "Dolna granica wygładzanych wysokości.",
    "gauss_do": "Górna granica wygładzanych wysokości.",
    "gauss_sx": "Siła wygładzania w poziomie.",
    "gauss_sy": "Siła wygładzania w pionie.",
    "plask_wl": "Wyrównuje eliptyczny obszar. Środek ustawisz kliknięciem na mapie.",
    "plask_x": "Środek płaskowyżu: 0 = lewa krawędź, 1 = prawa.",
    "plask_y": "Środek płaskowyżu: 0 = górna krawędź, 1 = dolna.",
    "plask_sx": "Szerokość płaskowyżu.",
    "plask_sy": "Rozciągłość płaskowyżu w pionie.",
    "plask_wys": "Wysokość, do której teren jest wyrównywany.",
    "fft_wl": "W środku mapy zostawia tylko formy o wybranych częstotliwościach.",
    "fft_od": "Dolna granica pasma. Więcej = znikają duże formy.",
    "fft_do": "Górna granica pasma. Mniej = znikają drobne szczegóły.",
    "fft_sila": "Jak mocno wynik filtru zastępuje oryginalny teren.",
}


class Dymek:
    """Krótki opis pokazywany po chwili trzymania kursora nad elementem."""
    def __init__(self, w, tekst):
        self.w, self.tekst, self.okno, self.timer = w, tekst, None, None
        for x in (w, *w.winfo_children()):
            x.bind("<Enter>", self._czekaj, add="+")
            for zd in ("<Leave>", "<ButtonPress>", "<MouseWheel>", "<Destroy>"):
                x.bind(zd, self._ukryj, add="+")

    def _czekaj(self, _):
        self._ukryj()
        self.timer = self.w.after(500, self._pokaz)

    def _pokaz(self):
        self.timer = None
        self.okno = o = tk.Toplevel(self.w)
        o.overrideredirect(True)
        o.attributes("-topmost", True)
        tk.Label(o, text=self.tekst, bg=POLE, fg=TEKST, font=("Segoe UI", 9), justify="left", wraplength=340,
                 padx=9, pady=6, highlightthickness=1, highlightbackground=AKCENT).pack()
        o.update_idletasks()
        x, y = self.w.winfo_pointerx() + 14, self.w.winfo_pointery() + 20
        if y + o.winfo_reqheight() > self.w.winfo_screenheight():
            y -= o.winfo_reqheight() + 30        # przy dolnej krawędzi ekranu: nad kursorem
        o.geometry(f"+{x}+{y}")

    def _ukryj(self, _=None):
        if self.timer:
            self.w.after_cancel(self.timer)
        if self.okno:
            self.okno.destroy()
        self.timer = self.okno = None


ROZMIARY = {"512 × 256": 512, "1024 × 512": 1024, "2048 × 1024": 2048}


def oczysc(dane):
    """Parametry z pliku: nieznane klucze pomija, a wartości sprowadza do dozwolonych zakresów."""
    if not isinstance(dane, dict):
        raise ValueError("plik nie zawiera zestawu parametrów")
    if "prog_sniegu" in dane:                    # starsze pliki: próg przeliczony na oba chłody
        s = silnik.PROG_SNIEGU / max(float(dane["prog_sniegu"]), .1)
        dane = dict(dane, **{k: float(dane.get(k, silnik.DOMYSLNE[k])) * s for k in ("zimno_szer", "zimno_wys")})
    p = dict(silnik.DOMYSLNE)
    for k, dom in silnik.DOMYSLNE.items():
        if k not in dane:
            continue
        v = dane[k]
        if isinstance(dom, bool):
            p[k] = bool(v)
        elif k == "okno_typ":
            p[k] = v if v in silnik.OKNA else dom
        elif k == "szerokosc":
            p[k] = v if v in ROZMIARY.values() else dom
        elif k == "ziarno":
            p[k] = max(0, min(999999, int(v)))
        else:
            od, do, _ = ZAKRESY[k]
            p[k] = type(dom)(max(od, min(do, float(v))))
    return p


class Pasek(tk.Canvas):
    """Prosty poziomy suwak; ten z ttk nie daje się sensownie ostylować na ciemno."""
    R = 8

    def __init__(self, rodzic, od, do, polecenie):
        super().__init__(rodzic, height=2 * self.R + 4, bg=PANEL, highlightthickness=0, cursor="hand2")
        self.od, self.do, self.v = od, do, od
        self.bind("<Configure>", lambda e: self._rysuj())
        for zd in ("<ButtonPress-1>", "<B1-Motion>"):
            self.bind(zd, lambda e: polecenie(self._wartosc(e.x)))

    def _wartosc(self, x):
        u = (x - self.R - 1) / max(self.winfo_width() - 2 * self.R - 2, 1)
        return self.od + min(1, max(0, u)) * (self.do - self.od)

    def set(self, v):
        self.v = v
        self._rysuj()

    def _rysuj(self):
        R, y, w = self.R, self.R + 2, self.winfo_width()
        x = R + 1 + (self.v - self.od) / (self.do - self.od) * (w - 2 * R - 2)
        self.delete("all")
        self.create_line(R, y, w - R, y, fill=POLE, width=5, capstyle="round")
        self.create_line(R, y, x, y, fill=AKCENT, width=5, capstyle="round")
        self.create_oval(x - R, y - R, x + R, y + R, fill=TEKST, outline=AKCENT, width=2)


class Suwak(ttk.Frame):
    def __init__(self, rodzic, app, klucz, etykieta, od, do, krok):
        super().__init__(rodzic)
        self.app, self.klucz, self.od, self.do, self.krok = app, klucz, od, do, krok
        self.miejsca = 0 if krok >= 1 else len(str(krok).split(".")[1])
        self.columnconfigure(0, weight=1)
        ttk.Label(self, text=etykieta).grid(row=0, column=0, sticky="w")
        self.pole = ttk.Entry(self, width=7, justify="right")
        self.pole.grid(row=0, column=1)
        self.skala = Pasek(self, od, do, self._zmien)
        self.skala.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 5))
        self.skala.bind("<Double-Button-1>", lambda e: self._zmien(silnik.DOMYSLNE[klucz]) or "break")
        self.pole.bind("<Return>", self._wpisz)
        self.pole.bind("<FocusOut>", self._wpisz)
        self.pokaz()

    def pokaz(self):
        v = self.app.p[self.klucz]
        self.pole.delete(0, "end")
        self.pole.insert(0, f"{v:.{self.miejsca}f}")
        self.skala.set(v)

    def _zmien(self, v):
        v = max(self.od, min(self.do, round(v / self.krok) * self.krok))
        v = type(silnik.DOMYSLNE[self.klucz])(round(v, 6))
        zmiana = v != self.app.p[self.klucz]
        self.app.p[self.klucz] = v
        self.pokaz()
        if zmiana:
            self.app.przelicz()

    def _wpisz(self, _):
        try:
            self._zmien(float(self.pole.get().replace(",", ".")))
        except (ValueError, OverflowError):
            self.pokaz()


class Aplikacja(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Generator map świata")
        self.geometry("1400x820")
        self.minsize(900, 560)
        self.configure(bg=TLO)
        self.p = dict(silnik.DOMYSLNE)
        self.wynik = None
        self.suwaki, self.przelaczniki, self.ramki = [], {}, {}
        self.zoom, self.sx, self.sy = 1.0, 0.5, 0.5
        self.zadania, self.wyniki = queue.Queue(), queue.Queue()
        self._timer = None
        self._styl()
        self._panel()
        self._widoki()
        self.bind_all("<MouseWheel>", self._kolko)
        self.bind("<Control-s>", lambda e: self.zapisz_obraz())
        self.bind("<F5>", lambda e: self.losuj())
        threading.Thread(target=self._pracuj, daemon=True).start()
        self.przelicz()
        self.after(30, self._odbierz)

    # ------------------------------------------------------------- wygląd
    def _styl(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=PANEL, foreground=TEKST, fieldbackground=POLE, bordercolor=POLE,
                    lightcolor=POLE, darkcolor=POLE, troughcolor=POLE, font=("Segoe UI", 10),
                    insertcolor=TEKST, arrowcolor=TEKST)
        s.configure("Tlo.TFrame", background=TLO)
        s.configure("Tytul.TLabel", font=("Segoe UI Semibold", 12))
        s.configure("Stan.TLabel", background=TLO, foreground=SZARY)
        s.configure("TButton", background=POLE, padding=6, relief="flat")
        s.map("TButton", background=[("active", "#384354")])
        s.configure("Akcent.TButton", background=AKCENT, foreground="#08121f", font=("Segoe UI Semibold", 10))
        s.map("Akcent.TButton", background=[("active", "#78baff")])
        for w in ("TCheckbutton", "TRadiobutton"):
            s.configure(w, indicatorbackground=POLE, indicatorforeground=AKCENT)
            s.map(w, background=[("active", PANEL)], indicatorbackground=[("selected", POLE)])
        s.map("TCombobox", fieldbackground=[("readonly", POLE)], foreground=[("readonly", TEKST)],
              selectbackground=[("readonly", POLE)], selectforeground=[("readonly", TEKST)])
        s.configure("TNotebook", background=TLO, borderwidth=0)
        s.configure("TNotebook.Tab", background=TLO, foreground=SZARY, padding=(16, 7),
                    bordercolor=TLO, lightcolor=TLO, darkcolor=TLO)
        s.map("TNotebook.Tab", background=[("selected", PANEL)], lightcolor=[("selected", AKCENT)],
              foreground=[("selected", TEKST)])
        for k, v in (("background", POLE), ("foreground", TEKST), ("selectBackground", AKCENT)):
            self.option_add(f"*TCombobox*Listbox.{k}", v)

    def _panel(self):
        lewy = ttk.Frame(self)
        lewy.pack(side="left", fill="y")
        dol = ttk.Frame(lewy, padding=(14, 10))
        dol.pack(side="bottom", fill="x")
        dol.columnconfigure((0, 1), weight=1, uniform="a")
        for i, (t, f, st, opis) in enumerate([
                ("Zapisz mapę PNG", self.zapisz_obraz, "Akcent.TButton", "Zapisuje kolorową mapę w pełnej rozdzielczości (Ctrl+S)."),
                ("Zapisz wysokości", self.zapisz_wysokosci, "TButton", "Zapisuje wysokości jako 16-bitowy obraz w szarości, np. do Blendera."),
                ("Zapisz ustawienia", self.zapisz_ustawienia, "TButton", "Zapisuje wszystkie suwaki do pliku, z którego odtworzysz tę mapę."),
                ("Wczytaj ustawienia", self.wczytaj_ustawienia, "TButton", "Odtwarza mapę z zapisanego pliku ustawień.")]):
            b = ttk.Button(dol, text=t, command=f, style=st)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
            Dymek(b, opis)

        self.pas = tk.Canvas(lewy, width=self.winfo_fpixels("1i") * 3.5, bg=PANEL, highlightthickness=0)
        przewijak = ttk.Scrollbar(lewy, command=self.pas.yview)
        self.pas.configure(yscrollcommand=przewijak.set)
        przewijak.pack(side="right", fill="y")
        self.pas.pack(fill="both", expand=True)
        w = ttk.Frame(self.pas, padding=14)
        okno = self.pas.create_window(0, 0, window=w, anchor="nw")
        w.bind("<Configure>", lambda e: self.pas.configure(scrollregion=self.pas.bbox("all")))
        self.pas.bind("<Configure>", lambda e: self.pas.itemconfigure(okno, width=e.width))

        self._tytul(w, "Świat")
        r = ttk.Frame(w)
        r.pack(fill="x", pady=(0, 8))
        ttk.Label(r, text="Ziarno").pack(side="left")
        b = ttk.Button(r, text="Losuj (F5)", command=self.losuj)
        b.pack(side="right")
        Dymek(b, OPISY["losuj"])
        self.ziarno = ttk.Entry(r, width=9, justify="right")
        self.ziarno.pack(side="right", padx=6)
        Dymek(self.ziarno, OPISY["ziarno"])
        self.ziarno.bind("<Return>", self._wpisz_ziarno)
        self.ziarno.bind("<FocusOut>", self._wpisz_ziarno)
        r = ttk.Frame(w)
        r.pack(fill="x", pady=(0, 8))
        ttk.Label(r, text="Rozdzielczość").pack(side="left")
        self.rozmiar = ttk.Combobox(r, values=list(ROZMIARY), state="readonly", width=13)
        self.rozmiar.pack(side="right")
        Dymek(self.rozmiar, OPISY["szerokosc"])
        self.rozmiar.bind("<<ComboboxSelected>>",
                          lambda e: self._ustaw("szerokosc", ROZMIARY[self.rozmiar.get()]))
        self._suwaki(w, SZUM)

        self._tytul(w, "Klimat i wygląd")
        self._suwaki(w, KLIMAT)
        self._przelacznik(w, "cieniowanie", "Cieniowanie rzeźby terenu")

        self._bloki(w, "Erozja i rzeki", WODA)
        self._bloki(w, "Filtry CPS", FILTRY)
        b = ttk.Button(w, text="Przywróć domyślne", command=lambda: self.wczytaj(silnik.DOMYSLNE))
        b.pack(fill="x", pady=14)
        Dymek(b, "Cofa wszystkie ustawienia do początkowych, także ziarno.")
        self._odswiez_panel()

    def _bloki(self, w, tytul, lista):
        """Grupa opcji z przełącznikiem; suwaki widać tylko, gdy opcja jest włączona."""
        self._tytul(w, tytul)
        for klucz, nazwa, suwaki in lista:
            blok = ttk.Frame(w)
            blok.pack(fill="x")
            self._przelacznik(blok, klucz, nazwa)
            self.ramki[klucz] = ramka = ttk.Frame(blok, padding=(22, 4, 0, 4))
            if klucz == "okno_wl":
                self.okno = ttk.Combobox(ramka, values=silnik.OKNA, state="readonly")
                self.okno.pack(fill="x", pady=(0, 6))
                Dymek(self.okno, OPISY["okno_typ"])
                self.okno.bind("<<ComboboxSelected>>", lambda e: self._ustaw("okno_typ", self.okno.get()))
            self._suwaki(ramka, suwaki)

    def _tytul(self, r, t):
        ttk.Label(r, text=t, style="Tytul.TLabel").pack(anchor="w", pady=(10, 8))

    def _suwaki(self, r, lista):
        for s in lista:
            x = Suwak(r, self, *s)
            x.pack(fill="x")
            Dymek(x, OPISY[x.klucz] + "\nDwuklik na suwaku: wartość domyślna.")
            self.suwaki.append(x)

    def _przelacznik(self, r, klucz, nazwa):
        v = self.przelaczniki[klucz] = tk.BooleanVar(self)

        def zmiana():
            self.p[klucz] = v.get()
            self._pokaz_ramki()
            self.przelicz()
        c = ttk.Checkbutton(r, text=nazwa, variable=v, command=zmiana)
        c.pack(anchor="w", pady=2)
        Dymek(c, OPISY[klucz])

    def _pokaz_ramki(self):
        for k, r in self.ramki.items():
            r.pack(fill="x") if self.p[k] else r.pack_forget()

    def _odswiez_panel(self):
        for s in self.suwaki:
            s.pokaz()
        for k, v in self.przelaczniki.items():
            v.set(self.p[k])
        self.ziarno.delete(0, "end")
        self.ziarno.insert(0, str(self.p["ziarno"]))
        self.rozmiar.set(next(n for n, s in ROZMIARY.items() if s == self.p["szerokosc"]))
        self.okno.set(self.p["okno_typ"])
        self._pokaz_ramki()

    def _widoki(self):
        prawy = ttk.Frame(self, style="Tlo.TFrame", padding=(10, 8))
        prawy.pack(side="left", fill="both", expand=True)
        self.stan = ttk.Label(prawy, style="Stan.TLabel", text="Generuję mapę… (pierwsze uruchomienie trwa kilka sekund dłużej)")
        self.stan.pack(side="bottom", fill="x", pady=(6, 0))
        self.karty = ttk.Notebook(prawy)
        self.karty.pack(fill="both", expand=True)

        k = ttk.Frame(self.karty)
        self.karty.add(k, text="Mapa")
        pasek = ttk.Frame(k, padding=(8, 6))
        pasek.pack(fill="x")
        self.podglad = tk.StringVar(self, "rgb")
        for t, v, opis in (("Kolory", "rgb", "Typy terenu: woda, plaża, nizina, las, góry, śnieg."),
                           ("Wysokość", "wys", "Wysokość w szarości: jaśniej = wyżej."),
                           ("Wysokość przed filtrami", "przed", "Sam szum, zanim zadziałały potęga, erozja i filtry CPS.")):
            b = ttk.Radiobutton(pasek, text=t, value=v, variable=self.podglad, command=self._rysuj_mape)
            b.pack(side="left", padx=6)
            Dymek(b, opis)
        b = ttk.Button(pasek, text="Cała mapa", command=self._reset_widoku)
        b.pack(side="right")
        Dymek(b, "Cofa przybliżenie i pokazuje całą mapę.")
        self.mapa = tk.Canvas(k, bg=TLO, highlightthickness=0, cursor="crosshair")
        self.mapa.pack(fill="both", expand=True)
        self.mapa.bind("<Configure>", lambda e: self._rysuj_mape())
        self.mapa.bind("<Motion>", self._kursor)
        self.mapa.bind("<ButtonPress-1>", self._chwyc)
        self.mapa.bind("<B1-Motion>", self._ciagnij)
        self.mapa.bind("<ButtonRelease-1>", self._pusc)

        self.fig3d, self.pl3d = self._wykres("Widok 3D")
        self.figw, self.plw = self._wykres("Widmo")
        self.karty.bind("<<NotebookTabChanged>>", lambda e: self._rysuj())

    def _wykres(self, nazwa):
        r = ttk.Frame(self.karty)
        self.karty.add(r, text=nazwa)
        f = Figure(facecolor=PANEL, layout="constrained")
        c = FigureCanvasTkAgg(f, r)
        c.get_tk_widget().configure(bg=PANEL, highlightthickness=0)
        c.get_tk_widget().pack(fill="both", expand=True)
        c.get_tk_widget().bind("<Map>", lambda e: self.after_idle(self._dopasuj, c), add="+")
        return f, c

    # ----------------------------------------------------------- obliczenia
    def _ustaw(self, klucz, v):
        self.p[klucz] = v
        self.przelicz()

    def przelicz(self):
        """Zbiera szybkie zmiany suwaka i zleca jedno obliczenie w tle."""
        if self._timer:
            self.after_cancel(self._timer)
        self._timer = self.after(40, self._zlec)

    def _zlec(self):
        self._timer = None
        self.zadania.put(dict(self.p))
        if self.p["eroz_wl"]:
            self.stan.configure(text="Liczę…")

    def _pracuj(self):
        gen = silnik.Generator()
        while True:
            p = self.zadania.get()
            while not self.zadania.empty():      # liczy się tylko najnowsze zlecenie
                p = self.zadania.get()
            try:
                self.wyniki.put(gen.licz(p))
            except Exception as e:               # błąd ma trafić do okna, a nie zabić wątek
                self.wyniki.put(e)

    def _odbierz(self):
        w = None
        while not self.wyniki.empty():
            w = self.wyniki.get()
        if isinstance(w, Exception):
            self.stan.configure(text=f"Błąd obliczeń: {w}")
        elif w is not None:
            self.wynik = w
            self._opis()
            self._rysuj()
        self.after(30, self._odbierz)

    def _opis(self):
        lad = 100 * np.mean(self.wynik["teren"] >= 2)
        snieg = 100 * np.mean(self.wynik["teren"] == silnik.SNIEG)
        self.stan.configure(text=f"Ląd {lad:.0f}%   ·   śnieg {snieg:.0f}%   ·   kółko myszy: zoom, przeciąganie: przesuwanie")

    # ------------------------------------------------------------- rysowanie
    def _rysuj(self):
        if self.wynik:
            (self._rysuj_mape, self._rysuj_3d, self._rysuj_widmo)[self.karty.index("current")]()

    def _uklad(self):
        """Prostokąt mapy na płótnie i widoczny wycinek (w ułamkach mapy)."""
        W, H = max(self.mapa.winfo_width(), 2), max(self.mapa.winfo_height(), 2)
        w = max(2, min(W, 2 * H))
        h = w // 2
        r = 0.5 / self.zoom
        self.sx, self.sy = min(max(self.sx, r), 1 - r), min(max(self.sy, r), 1 - r)
        return (W - w) // 2, (H - h) // 2, w, h, self.sx - r, self.sy - r, 1 / self.zoom

    def _rysuj_mape(self):
        if not self.wynik:
            return
        a = self.wynik[self.podglad.get()]
        if a.ndim == 2:
            a = (a * 255).astype(np.uint8)
        x, y, w, h, u, v, d = self._uklad()
        H, W = a.shape[:2]
        filtr = Image.Resampling.NEAREST if w > W * d * 1.5 else Image.Resampling.BILINEAR
        im = Image.fromarray(a).resize((w, h), filtr, box=(u * W, v * H, min((u + d) * W, W), min((v + d) * H, H)))
        self._foto = ImageTk.PhotoImage(im)      # referencja, bez niej tk gubi obraz
        self.mapa.delete("all")
        self.mapa.create_image(x, y, image=self._foto, anchor="nw")

    @staticmethod
    def _dopasuj(plotno):
        """Matplotlib gubi rozmiar przy skalowaniu ekranu >100%, więc podajemy go wprost."""
        w = plotno.get_tk_widget()
        plotno.resize(SimpleNamespace(width=max(w.winfo_width(), 50), height=max(w.winfo_height(), 50)))

    def _rysuj_3d(self):
        m, rgb, morze = self.wynik["wys"], self.wynik["rgb"], self.wynik["p"]["poziom_morza"]
        k = m.shape[1] // 170
        z = np.maximum(m[::k, ::k], morze)
        y, x = np.mgrid[:z.shape[0], :z.shape[1]]
        kat = (self.fig3d.axes[0].elev, self.fig3d.axes[0].azim) if self.fig3d.axes else (40, -70)
        kolory = np.asarray(Image.fromarray(rgb).reduce(k)) / 255   # średnia z bloku, żeby rzeki nie znikały
        self.fig3d.clear()
        ax = self.fig3d.add_subplot(projection="3d", facecolor=PANEL)
        ax.plot_surface(x, -y, z, facecolors=kolory, rcount=200, ccount=200,
                        linewidth=0, antialiased=False, shade=False)
        ax.set_box_aspect((2, 1, .3), zoom=1.35)
        ax.set_zlim(morze, 1)
        ax.set_axis_off()
        ax.view_init(*kat)
        self._dopasuj(self.pl3d)

    def _rysuj_widmo(self):
        self.figw.clear()
        a, b = self.figw.subplots(1, 2)
        m = self.wynik["wys"]
        F = np.log10(np.abs(np.fft.fftshift(np.fft.fft2(m - m.mean()))) + 1e-3)
        a.imshow(F, extent=(-.5, .5, .5, -.5), cmap="magma", aspect="auto", vmin=np.percentile(F, 5))
        a.set(title="Widmo amplitudowe po filtrach (log)", xlabel="częstotliwość X [1/px]", ylabel="częstotliwość Y [1/px]")
        for klucz, nazwa, kol in (("przed", "przed filtrami", SZARY), ("wys", "po filtrach", AKCENT)):
            b.loglog(*silnik.widmo_radialne(self.wynik[klucz]), color=kol, label=nazwa)
        b.set(title="Średnia moc widma", xlabel="częstotliwość [1/px]", ylabel="moc")
        b.legend(facecolor=POLE, edgecolor=POLE, labelcolor=TEKST)
        for ax in (a, b):
            ax.set_facecolor(TLO)
            ax.tick_params(colors=SZARY, which="both")
            ax.title.set_color(TEKST)
            ax.xaxis.label.set_color(SZARY)
            ax.yaxis.label.set_color(SZARY)
            for s in ax.spines.values():
                s.set_color(POLE)
        self._dopasuj(self.plw)

    # ----------------------------------------------------------------- mysz
    def _na_mapie(self, e):
        x, y, w, h, u, v, d = self._uklad()
        a, b = (e.x - x) / w, (e.y - y) / h
        return (u + a * d, v + b * d) if 0 <= a < 1 and 0 <= b < 1 else None

    def _kursor(self, e):
        poz = self._na_mapie(e) if self.wynik else None
        if not poz:
            return
        m = self.wynik["wys"]
        i, j = int(poz[1] * m.shape[0]), int(poz[0] * m.shape[1])
        szer = 90 - 180 * poz[1]
        self.stan.configure(text=f"x {j}, y {i}   ·   szerokość {abs(szer):.0f}°{'N' if szer >= 0 else 'S'}   ·   "
                                 f"wysokość {m[i, j]:.3f}   ·   {silnik.TERENY[self.wynik['teren'][i, j]][0]}")

    def _chwyc(self, e):
        self._start = (e.x, e.y, self.sx, self.sy)
        self._ruch = False

    def _ciagnij(self, e):
        x0, y0, sx, sy = self._start
        if abs(e.x - x0) + abs(e.y - y0) > 4:
            self._ruch = True
        if self._ruch:
            _, _, w, h, _, _, d = self._uklad()
            self.sx, self.sy = sx - (e.x - x0) / w * d, sy - (e.y - y0) / h * d
            self._rysuj_mape()

    def _pusc(self, e):
        poz = self._na_mapie(e)
        if not self._ruch and poz and self.p["plask_wl"]:
            self.p["plask_x"], self.p["plask_y"] = round(poz[0], 2), round(poz[1], 2)
            self._odswiez_panel()
            self.przelicz()

    def _kolko(self, e):
        cel = self.winfo_containing(e.x_root, e.y_root)
        if cel is self.mapa:
            e.x, e.y = e.x_root - self.mapa.winfo_rootx(), e.y_root - self.mapa.winfo_rooty()
            przed = self._na_mapie(e)
            self.zoom = min(16.0, max(1.0, self.zoom * (1.25 if e.delta > 0 else .8)))
            po = self._na_mapie(e)
            if przed and po:                     # punkt pod kursorem zostaje na miejscu
                self.sx += przed[0] - po[0]
                self.sy += przed[1] - po[1]
            self._rysuj_mape()
        elif cel and str(cel).startswith(str(self.pas)):
            self.pas.yview_scroll(-1 if e.delta > 0 else 1, "units")

    def _reset_widoku(self):
        self.zoom = 1.0
        self._rysuj_mape()

    # ----------------------------------------------------------- ziarno i pliki
    def losuj(self):
        self.p["ziarno"] = random.randrange(1_000_000)
        self._odswiez_panel()
        self.przelicz()

    def _wpisz_ziarno(self, _):
        try:
            v = max(0, min(999_999, int(self.ziarno.get())))
        except ValueError:
            v = self.p["ziarno"]
        self.ziarno.delete(0, "end")
        self.ziarno.insert(0, str(v))
        if v != self.p["ziarno"]:
            self._ustaw("ziarno", v)

    def wczytaj(self, p):
        self.p = oczysc(p)
        self._odswiez_panel()
        self.przelicz()

    def _zapis(self, tytul, nazwa, roz, zapisz):
        if not self.wynik:
            return
        f = filedialog.asksaveasfilename(title=tytul, initialfile=nazwa, defaultextension=roz,
                                         filetypes=[(roz[1:].upper(), "*" + roz)])
        if f:
            try:
                zapisz(f)
                self.stan.configure(text=f"Zapisano: {f}")
            except OSError as e:
                messagebox.showerror("Nie udało się zapisać", str(e))

    def zapisz_obraz(self):
        w = self.wynik
        self._zapis("Zapisz mapę", f"mapa_{self.p['ziarno']}.png", ".png", lambda f: Image.fromarray(w["rgb"]).save(f))

    def zapisz_wysokosci(self):
        w = self.wynik
        self._zapis("Zapisz wysokości (16-bit PNG)", f"wysokosci_{self.p['ziarno']}.png", ".png",
                    lambda f: Image.fromarray((w["wys"] * 65535).astype(np.uint16)).save(f))

    def zapisz_ustawienia(self):
        def zapisz(f):
            with open(f, "w", encoding="utf-8") as plik:
                json.dump(self.p, plik, ensure_ascii=False, indent=2)
        self._zapis("Zapisz ustawienia", f"mapa_{self.p['ziarno']}.json", ".json", zapisz)

    def wczytaj_ustawienia(self):
        f = filedialog.askopenfilename(title="Wczytaj ustawienia", filetypes=[("JSON", "*.json")])
        if f:
            try:
                with open(f, encoding="utf-8") as plik:
                    self.wczytaj(json.load(plik))
            except (OSError, ValueError, TypeError) as e:
                messagebox.showerror("Nie udało się wczytać", str(e))


if __name__ == "__main__":
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)   # ostry obraz przy skalowaniu ekranu
    Aplikacja().mainloop()
