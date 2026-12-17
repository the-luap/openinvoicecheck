# OpenInvoCheck (OIC)

**Rechnungsprüfung im Eigenbetrieb** · Entwicklungsstand 0.3 mit ausführbarer Webanwendung und lokaler Dokumentation.

Die Prüfsoftware soll beim Käufer laufen. Auch wenn der Lieferant lediglich ein PDF oder XML per Mail schickt, kann der Käufer die Rechnung mit bestätigten Bestell-, Lieferanten- und Kontodaten vergleichen. Die vier Ausgänge der Referenzlogik sind Sperre, Klärung, Vier-Augen-Prüfung und Regelprozess. Keiner löst eine Zahlung aus.

## Einstieg

Mit Docker, Compose v2 und OpenSSL im Projektordner starten.

```sh
./start.sh
```

Die [lokale Demo](http://127.0.0.1:8845/) öffnen, „Buchhaltung“ wählen und mit **RE-1042** beginnen. Die [Betriebsanleitung](docs/Betrieb.md) führt durch Rückruf, Rollenwechsel, Bankabgleich, Dateieingang, Sicherung und Wiederherstellung. Zum Anhalten `./ops/oic stop` verwenden.

**Nur Testdaten verwenden.** Die Demo hat frei wählbare Rollen. Alle Entscheidungen und Reservierungen bleiben im Beobachtungsmodus. Die Anwendung kann keine Zahlungen auslösen oder im ERP verhindern.

Der [Implementierungsplan](docs/Implementierungsplan.md) beschreibt den Weg vom Referenzmodell zum Pilotbetrieb. Zum Plan gehören das [Bedienkonzept](docs/planung/Bedienkonzept.md), ein [klickbarer Entwurf der Prüfakte](docs/planung/pruefakte.html) mit drei Beispielen und die [Anleitungen für externe Prüfungen](docs/planung/Externe-Pruefungen.md).

**[docs/index.html](docs/index.html)** im Browser öffnen. Die Lesefassung mit allen vier Diagrammen und der [interaktive Stresstest](demo/rechnungen-pruefen.html) funktionieren lokal, ohne Webserver. Nur die externen Quellenlinks benötigen Internet.

| Inhalt | Wo zu finden |
|---|---|
| Prüfprozess, Rückruf, ITP, Datenmodell, API, Betrieb und Abnahme | [Technisches Konzept](docs/ITP-MVP-Konzept.md) |
| Architektur und Abläufe als skalierbare Grafiken | [Versand](docs/diagramme/01.svg) · [Prüfungen](docs/diagramme/02.svg) · [Erste Rechnung](docs/diagramme/03.svg) · [Eigenbetrieb](docs/diagramme/04.svg) |
| Acht Betrugs- und Vergleichsfälle mit zwei Arten von Referenzdaten | [Simulation](demo/rechnungen-pruefen.html) |
| Python-Modell und 31 Tests | [oic/policy.py](oic/policy.py) · [tests/test_policy.py](tests/test_policy.py) |
| Technischer Review mit zehn Beispielfällen | [Anleitung](docs/review/README.md) · [PDF](docs/review/ITP-Technikreview.pdf) · [Beispiele](checks/review_cases.py) |
| Logos, Favicons und Gestaltungshinweise | [Markenhandbuch](assets/brand/README.md) · [Vorschau](assets/brand/OpenInvoCheck-Vorschau.png) |
| Weitere reproduzierbare Prüfungen | [6.000 Zustandskombinationen](checks/matrix.py) · [ITP-Beispiele](checks/itp_vectors.py) · [Demo-Test](checks/demo.cjs) |

Für die Umsetzung gilt die [MVP-Spezifikation](docs/ITP-MVP-Konzept.md). Für ITP gilt `_itp`. Ein QR-Code ist nicht Teil des Piloten.

## Was heute läuft

Das Python-Modell wertet bereits erhobene Befunde aus. Ein Banktreffer allein bestätigt kein neues Zahlungskonto. Fehlt für das erste Konto ein unabhängig bestätigter Vertrag oder ein vollständiger ITP-Nachweis inklusive Kontoattest, fordert die Regel einen Rückruf. Ein geändertes Konto erfordert im Pilot immer eine unabhängige Bestätigung. Auch nach erfolgreicher Prüfung bleibt beim Erstkonto die menschliche Vier-Augen-Prüfung erforderlich.

Die Webanwendung verbindet Rollen und Prüfakten mit versionierten Entwürfen, verschlüsselten Nachweisen, einem isolierten Dateiparser, KoSIT-Validierung und lesenden CSV-Importen für Bestellungen und Zahlungsjournal. Die [lokale API](docs/openapi.json) verwendet Sitzungsanmeldung, CSRF-Schutz und Wiederholungsschlüssel. Die [statische Simulation](demo/rechnungen-pruefen.html) bleibt als unabhängiges Lehrbeispiel erhalten.

Der [Anschlussleitfaden](docs/Anschluesse.md) beschreibt den optionalen IMAP-Eingang, Bestellabruf per HTTPS, BAV-v4-Abfragen und das begrenzte ITP-Austauschprofil. Mustang prüft PDF/A-3 und EN 16931. Der Pilotbericht zeigt Stichproben und Kennzahlen für 28 Tage. Die Demo nutzt keine Livezugänge.

Ausstehend bleiben die Abnahme mit konkreten Anbietern, eine vollständige eigenständige ITP-Verifikation einschließlich Kontoattesten, die versionsgenaue ZUGFeRD-Abnahme und der Praxistest. Eine verbindliche ERP-Sperre wird laut Plan erst nach dem Beobachtungspilot entschieden.

### Entwicklung und Tests

Für die Anwendung ist Python 3.13 vorgesehen. Die folgenden Tests nutzen lokal SQLite. Der Test für parallele Reservierungen läuft nur auf PostgreSQL, beispielsweise im Compose-Projekt.

```sh
uv venv --python 3.13
uv pip install -r requirements-qa.txt
.venv/bin/coverage run manage.py test oic.acceptance oic.quality tests --noinput
.venv/bin/coverage report
docker exec oic-demo-web-1 python manage.py test oic.acceptance oic.quality --noinput
npm install --prefix data/qa --ignore-scripts axe-core@4.14.1
.venv/bin/python -m playwright install chromium
.venv/bin/python manage.py test checks.browser --noinput
./checks/validators.sh
```

Die CI verlangt mindestens 95,01 % Zeilenabdeckung im Anwendungscode. Die Browserläufe verwenden eine eigene Testdatenbank und prüfen den Rollenwechsel, Tastaturbedienung, mobile Breite und automatisierbare WCAG-Regeln. Die Validatorprüfung benötigt das lokal gebaute Parser-Image und lädt zwei per SHA-256 fixierte Referenzdateien. Ein manueller Test mit assistiven Technologien bleibt erforderlich.

### Referenzmodell starten

Im Projektordner mit Python ab Version 3.10 ausführen. Für diese Befehle genügt die Standardbibliothek.

```bash
python3 -B -m oic.policy
python3 -B -m unittest discover -s tests -v
python3 -B -m checks.matrix
python3 -B -m checks.review_cases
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
