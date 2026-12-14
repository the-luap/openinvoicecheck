# Sichere Rechnungsprüfung mit ITP

**Stand 0.1 · 14. Dezember 2026** · Technisches Konzept und ausführbares Entscheidungsmodell für den dezentralen Rechnungseingang.

Die Prüfsoftware soll beim Käufer laufen. Auch wenn der Lieferant lediglich ein PDF oder XML per Mail schickt, kann der Käufer die Rechnung mit bestätigten Bestell-, Lieferanten- und Kontodaten vergleichen. Die vier Ausgänge der Referenzlogik sind Sperre, Klärung, Vier-Augen-Prüfung und Regelprozess. Keiner löst eine Zahlung aus.

## Einstieg

Nach dem Entpacken oder Klonen **[index.html](index.html)** im Browser öffnen. Die Lesefassung mit allen vier Diagrammen und der [interaktive Stresstest](demo/rechnungen-pruefen.html) funktionieren lokal, ohne Webserver. Nur die externen Quellenlinks benötigen Internet.

| Inhalt | Wo zu finden |
|---|---|
| Prüfprozess, Rückruf, ITP, Datenmodell, API, Betrieb und Abnahme | [Technisches Konzept](ITP-MVP-Konzept.md) |
| Architektur und Abläufe als skalierbare Grafiken | [Versand](docs/diagramme/01.svg) · [Prüfungen](docs/diagramme/02.svg) · [Erste Rechnung](docs/diagramme/03.svg) · [Eigenbetrieb](docs/diagramme/04.svg) |
| Acht Betrugs- und Vergleichsfälle mit zwei Arten von Referenzdaten | [Simulation](demo/rechnungen-pruefen.html) |
| Python-Modell und 31 Tests | [policy.py](policy.py) · [test_policy.py](test_policy.py) |
| Weitere reproduzierbare Prüfungen | [6.000 Zustandskombinationen](checks/matrix.py) · [ITP-Beispiele](checks/itp_vectors.py) · [Demo-Test](checks/demo.cjs) |

Für die Umsetzung gilt die [MVP-Spezifikation](ITP-MVP-Konzept.md). Für ITP gilt `_itp`. Ein QR-Code ist nicht Teil des Piloten.

## Was heute läuft

Das Python-Modell wertet bereits erhobene Befunde aus. Ein Banktreffer allein bestätigt kein neues Zahlungskonto. Fehlt für das erste Konto ein unabhängig bestätigter Vertrag oder ein vollständiger ITP-Nachweis inklusive Kontoattest, fordert die Regel einen Rückruf. Ein geändertes Konto erfordert im Pilot immer eine unabhängige Bestätigung. Auch nach erfolgreicher Prüfung bleibt beim Erstkonto die menschliche Vier-Augen-Prüfung erforderlich.

Die Demo zeigt die Aussagekraft einzelner Kontrollen und nutzt fiktive Daten. Die Bankanbindung, Dokumentenverarbeitung, der vollständige ITP-Verifizierer, das Web-Frontend und eine technische Sperre im ERP sind weitere Entwicklungsschritte. Die Häkchen in der Roadmap bezeichnen den geplanten Umfang.

### Referenzmodell starten

Im Projektordner mit Python ab Version 3.10 ausführen. Für diese drei Befehle genügt die Standardbibliothek.

```bash
python3 -B policy.py
python3 -B -m unittest -v
python3 -B -m checks.matrix
```

Die Matrix variiert Versandweg, Kontostatus, Bankbefund, ITP-Status und vier Wahrheitswerte. Die 6.000 Kombinationen prüfen die Regeln für diese Auswahl. Sie lassen keine Rückschlüsse auf reale Betrugsquoten zu.

### Optionale Prüfungen

Der Abgleich mit den [zwei Beispielen aus ITP Core, Anhang C](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#appendix-C) verwendet das Paket `cryptography`. Die [Testdaten](checks/itp-core-00.json) enthalten öffentliche Testschlüssel, Beispielangaben und Vergleichswerte. Der Test rekonstruiert die signierten Bytes für genau diese beiden Fälle und prüft auch eine nachträgliche Änderung. Eine produktive Vertrauenskette ist damit nicht geprüft.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-checks.txt
.venv/bin/python -B -m checks.itp_vectors
```

Die Simulation lässt sich optional mit Node.js in 16 Kombinationen prüfen. Das Skript testet die Zustände mit einem vereinfachten DOM-Modell.

```bash
node checks/demo.cjs
```

Pandoc erzeugt die Lesefassung aus dem technischen Konzept und den vier SVG-Dateien. Mit der Option `--diagramme` aktualisiert das Skript zusätzlich die Grafiken aus den [Mermaid-Dateien](docs/diagramme/). Dafür muss Graphviz (`dot`) installiert sein.

```bash
python3 tools/lesefassung.py
```

## Ursprüngliche ZIP

Das Git-Tag `referenz-0.1` markiert die drei unveränderten Dateien der ersten ZIP. Der Branch `main` enthält alle Ergänzungen. Die ursprünglichen Dateiinhalte lassen sich so als neues Archiv exportieren.

```bash
git archive --format=zip -o ../ITP-Referenz-Export.zip referenz-0.1
```

## Projektgrenzen und Veröffentlichung

Die ITP-Grundlage ist auf [Core -00](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html) und [Lifecycle -00](https://datatracker.ietf.org/doc/html/draft-martinez-itp-lifecycle-00) festgelegt. Die Fassungen sind experimentelle Entwürfe.

Apache-2.0 ist ein Vorschlag. Es wurde keine Lizenz erteilt. Echte Rechnungen, Bankdaten, Schlüssel und Zugangsdaten gehören nicht ins Repository.
