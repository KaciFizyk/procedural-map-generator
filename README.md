# Generator map świata

Aplikacja, która tworzy mapy świata z szumu Perlina, kształtuje je filtrami
z cyfrowego przetwarzania sygnałów i żłobi w nich doliny oraz rzeki za pomocą
prostego modelu erozji. Mapa zmienia się na bieżąco podczas przesuwania suwaków.

Projekt powstał w czerwcu 2025 (ostatnia wersja: 24.06.2025) na przedmiot Cyfrowe
Przetwarzanie Sygnałów (CPS). W grudniu 2026 został ulepszony i rozwinięty z pomocą Claude.

![Okno programu z wyspą po erozji i rzekami](docs/app.png)

## Możliwości

- **Szum:** ziarno, skala, oktawy, persystencja, lakunarność, rozdzielczość do 2048 × 1024
- **Filtry CPS:** okna Hanna i Tukeya (wyspy, jeziora), filtr górnoprzepustowy (archipelagi),
  filtr Gaussa dla wybranego przedziału wysokości, płaskowyż, filtr pasmowoprzepustowy FFT
- **Erozja:** doliny żłobione przez spływającą wodę i osuwanie się zboczy
- **Rzeki i jeziora:** rzeki poszerzają się z każdym dopływem, a zagłębienia bez odpływu
  stają się jeziorami
- **Klimat:** poziom morza, śnieg na biegunach i w górach
- **Widoki:** mapa 2D z przybliżaniem, teren 3D, widmo przed filtrami i po nich
- **Zapis:** kolorowa mapa, 16-bitowa mapa wysokości (PNG) i ustawienia (JSON)

### Erozja

Ten sam świat bez erozji i rzek (po lewej) oraz z nimi (po prawej):

![Zachodnia część mapy przed erozją i po niej](docs/erosion_before_after.png)

### Widmo

Pokazuje, co filtry robią w dziedzinie częstotliwości:

![Widmo 2D i średnia moc przed filtrami i po nich](docs/spectrum.png)

### Widok 3D

![Wyspa w widoku 3D](docs/view3d.png)

## Uruchomienie

Potrzebny jest Python 3 z biblioteką Tkinter.

```
pip install -r requirements.txt
python gui.py
```

Pierwsze uruchomienie i pierwsze włączenie erozji trwają kilka lub kilkanaście sekund
dłużej, bo Numba kompiluje wtedy kod.

Po najechaniu kursorem na dowolną opcję pojawia się jej krótki opis.


## Pliki

| Plik | Opis |
|---|---|
| `silnik.py` | Szum, filtry, erozja, rzeki i kolorowanie. Nie zależy od okna programu |
| `gui.py` | Okno programu (Tkinter) |
