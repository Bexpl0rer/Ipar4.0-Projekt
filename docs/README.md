# Dokumentáció és demonstráció

A mappa tartalmazza a beadandó Word- és PDF-változatát, az ábrák forrásfájljait, a 100 seedes statisztikai elemzést és a működési videót. A videó a projekt `simulator.py` és `controller.py` programjain át, helyi MQTT brokerrel előállított 48 modellórás naplókat játssza vissza. A talajfolyamat és a szenzormérés szimulált, a videó nem valós érzékelőfelvétel és nem késleltetésmérés.

## MQTT-demó és videó újragenerálása

A repository gyökerében telepítsd a projekt Paho kliensét és a videódemóhoz használt helyi AMQTT brokert:

```sh
python -m pip install -r requirements.txt -r docs/requirements-demo.txt
```

Indítsd a helyi brokert és a vezérlőt két külön terminálban:

```sh
amqtt -c docs/amqtt-demo.yml
python -m controller --host 127.0.0.1 --port 1883 --lower-threshold 50 --upper-threshold 60
```

Harmadik terminálban hozd létre a két 48 modellórás futásnaplót, azonos seed és zajbeállítás mellett:

```sh
python -m simulator --host 127.0.0.1 --port 1883 --mode single --hours 48 --seed 42 --noise-pp 0.5 --output docs/mqtt_demo_single.csv
python -m simulator --host 127.0.0.1 --port 1883 --mode average --hours 48 --seed 42 --noise-pp 0.5 --output docs/mqtt_demo_average.csv
```

Mindkét futás 576 ötperces rekordot ír. A videó elkészítéséhez telepítsd az FFmpeg-et és a Pillow-t, majd futtasd:

```sh
python -m pip install -r docs/requirements-docs.txt
python docs/make_demo_video.py
```

A videó a `docs/rendszerbemutato.mp4` fájlt írja felül. A `make_demo_video.py` kizárólag CSV-naplókat rajzol; az MQTT-kommunikációt a fenti szimulátorfuttatások végzik.

## Jelentés és statisztikai elemzés

A párosított offline vizsgálat az alkalmazás saját talajmodell- és vezérlési függvényeit használja, broker nélkül:

```sh
python docs/monte_carlo.py --runs 100 --first-seed 0 --csv docs/monte_carlo_results.csv
```

A Word-dokumentum és az ábrák újraépítéséhez szükséges csomagok:

```sh
python -m pip install -r docs/requirements-docs.txt
python docs/build_documentation.py
```

A PDF előállítható LibreOffice Writerből a dokumentum exportálásával. A Word-fájl szövege, hivatkozásai és táblázatai szerkeszthetők; a diagramok képként szerepelnek, a táblázatok cellái szövegként kijelölhetők.
