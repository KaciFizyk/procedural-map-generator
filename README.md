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

Potrzebny jest Python 3 z biblioteką Tkinter. Program powstał i był testowany
na Windowsie z Pythonem 3.12.

```
pip install -r requirements.txt
python gui.py
```

Pierwsze uruchomienie i pierwsze włączenie erozji trwają kilka lub kilkanaście sekund
dłużej, bo Numba kompiluje wtedy kod.

Po najechaniu kursorem na dowolną opcję pojawia się jej krótki opis.

## Jak działa erozja

Każdy krok liczony jest na siatce 512 × 256:

1. Dla każdego pola wyznaczany jest kierunek spływu wody. Zagłębienia wypełniają się,
   aż woda się przeleje (*priority-flood*, Barnes i in. 2014).
2. Sumowana jest zlewnia `A`, czyli powierzchnia, z której woda spływa do danego pola.
3. Teren obniża się w tempie proporcjonalnym do `sqrt(A) * spadek` (*stream power law*),
   liczonym schematem niejawnym (Braun i Willett 2013).
4. Zbocza są wygładzane przez dyfuzję.

Model zakłada wszędzie jednakowy deszcz i jednakowo twardą skałę, a zmyty materiał
znika, zamiast się osadzać.

## Pliki

| Plik | Opis |
|---|---|
| `silnik.py` | Szum, filtry, erozja, rzeki i kolorowanie. Nie zależy od okna programu |
| `gui.py` | Okno programu (Tkinter) |
