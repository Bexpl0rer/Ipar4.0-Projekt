# Ipar4.0-Projekt

Háromzónás üvegházi öntözés Python-szimulációja. A program MQTT-n küldi a
talajmodell méréseit a vezérlőnek, amely a középső zóna vagy a három zóna
mérésének átlaga alapján dönt a közös szelepről. A futás ötpercenkénti
eredményeit CSV-fájlba menti.

## Futtatás

Python 3.9 vagy újabb és egy helyi Mosquitto broker szükséges. Telepítsd a
függőséget:

```powershell
py -m pip install -r requirements.txt
```

Indítsd el a Mosquitto brokert, majd külön terminálokban előbb a vezérlőt,
utána a szimulátort. A szimulátor indítása előtt várd meg a vezérlő
`Listening on` üzenetét.

```powershell
py -m controller --lower-threshold 50 --upper-threshold 60
```

```powershell
py -m simulator --mode single --seed 42 --output single.csv
py -m simulator --mode average --seed 42 --output average.csv
```

A két szimulációt egymás után futtasd. Mindkettő egy hétnyi modellidőt számol
ki, és az eredményeket a megadott CSV-fájlba írja. A 100 seedes összehasonlítás
összesítő és lépésenkénti CSV-jét ezzel készítheted el. Az összesítő csak a
vízfogyasztást és a három zóna 40% alatti idejének összegét közli zónaórában.
A lépésnapló zónánkénti állapotadataiból ellenőrizhető az összesítés:

```powershell
py -m analyze_strategies --csv comparison_100_seeds.csv --steps-csv comparison_100_seeds_steps.csv
```

## Grafikus bemutató

Indítsd el előbb a helyi Mosquitto brokert, majd futtasd:

```powershell
py -m dashboard
```

Az ablakból választhatsz `single` vagy `average` módot és seedet. Az **Indítás**
gomb elindítja a vezérlőt és a szimulátort; az ablak a szimulátor CSV-naplójából
rajzolja a három zóna nedvességét, és mutatja a szelep állapotát, a kijuttatott
vizet, valamint a 40% alatti összesített zónaidőt. A futás teljes hétnyi modellidőt
számol. A „Szünet lépésenként” mezővel lassítható a bemutató; 40 ms beállítással
körülbelül 80 másodpercig tart. A CSV-fájlnév megadható a mezőben, a **Tallózás**
gombbal pedig kiválasztható a mentési hely. A CSV-naplókat a Git figyelmen kívül hagyja.

A grafikus ablakhoz Tkinter szükséges. A hivatalos Windows Python-telepítő ezt
tartalmazza; Linuxon a disztribúció Tkinter-csomagját is telepíteni kell.
Futás közben az eredmények ideiglenes CSV-fájlba kerülnek. A futás végén a
dashboard megkérdezi, hogy elmentse-e őket a megadott fájlnévvel; nemleges
válasznál az ideiglenes kimenetet törli. Leállított futásnál az addigi részleges
eredmények mentéséről kérdez.

## Tesztek

A tesztek a talajmodellt, a vezérlési szabályokat és az MQTT-adatutat
ellenőrzik. MQTT-integrációs tesztekhez előbb indítsd el a Mosquitto brokert.

PowerShell:

```powershell
$env:MQTT_TEST_PORT = '1883'
py -m unittest discover -v
```

Linux/macOS:

```bash
MQTT_TEST_PORT=1883 python3 -m unittest discover -v
```
