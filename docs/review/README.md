# Technischer Review der Rechnungsprüfung

Stand 15. Dezember 2026. Einstieg über [ITP-Technikreview.pdf](ITP-Technikreview.pdf). Dieses Paket enthält die lokale Entscheidungslogik, synthetische Beispiele und Tests. Es benötigt keine Bank-, Postfach- oder ERP-Zugangsdaten. Die Programme lesen keine echten Rechnungen ein und lösen keine Zahlungen aus.

## In fünf Minuten prüfen

Im Projektstamm von OpenInvoCheck mit Python ab Version 3.10 ausführen. Für die folgenden Befehle reicht die Standardbibliothek aus.

```bash
python3 -B -m checks.review_cases
python3 -B -m unittest -v
python3 -B -m checks.matrix
```

Der erste Befehl erzeugt die zehn Fälle von Seite 5 mit dem jeweiligen Grund. Danach folgen die beiden Konten A und B. Die letzte Zeile zeigt die Auswirkung eines falsch zugeordneten Rückrufs. Ein fälschlich übernommener positiver Befund lässt Entwurf B zur Vier-Augen-Prüfung gelangen. Bei korrekter Zuordnung verlangt das Modell eine Klärung. Die Zuordnung im Beispiel ist absichtlich vereinfacht. Die geplante dauerhafte Bindung aller Nachweise an die Version des Zahlungsentwurfs muss erst implementiert werden.

Der zweite Befehl prüft 31 Einzeltests. Der dritte variiert Versandweg, Kontohistorie, Bankbefund, ITP-Status und vier Wahrheitswerte. Die 6.000 Kombinationen ergeben 4.336 Sperren, 1.573 Klärungen, 53 Vier-Augen-Prüfungen und 38 Übergaben in den Regelprozess. Diese Verteilung gilt nur für die gewählte Testmatrix. Die Programme enthalten weder eine echte Betrugsstatistik noch einen vollständigen Nachweis aller möglichen Zustände.

## Optionale Signaturbeispiele

Mit Python 3.12 und cryptography 50.0.0 geprüft. Die Paketinstallation benötigt eine erreichbare Paketquelle oder einen lokalen Paketcache. Die Tests laufen danach lokal.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-checks.txt
.venv/bin/python -B -m checks.itp_vectors
```

Unter Windows heißt der Interpreter in der virtuellen Umgebung `.venv\Scripts\python.exe`. Die zwei Fälle EUR und JPY prüfen Hashwerte, Ed25519-Signaturen und eine nachträgliche Veränderung anhand von [ITP Core -00, Anhang C](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#appendix-C). Sie verwenden öffentliche Testschlüssel. Die Aussage endet bei diesen Beispielen. Vertrauensanker, Firmenidentität, Kontoatteste, Zeit, Schlüsseltausch und Widerruf sind getrennt zu validieren.

## Besonders hilfreiches Feedback

- Einen konkreten Geschäftsfall nennen, den die Regeln falsch einstufen. Welche Eingabe, welches beobachtete Ergebnis und welche Erwartung gibt es?
- Einen plausiblen Fall benennen, bei dem mehrere vermeintlich unabhängige Angaben dieselbe Quelle haben.
- Die kleinste sinnvolle Integration in einen realen ERP- und Bankprozess skizzieren. Wo kann eine spätere Änderung sicher erkannt werden?
- Entscheiden, ob der lokale Prozess ohne ITP für den ersten Pilot ausreichend Nutzen hat. Welche Kosten oder Fehlalarme würden gegen den Betrieb sprechen?

## Herkunft

Das Reviewpaket basiert auf dem Projektstand `v0.1.0`. Die Beispiele in [checks/review_cases.py](../../checks/review_cases.py) verwenden dieselbe [Entscheidungslogik](../../oic/policy.py) wie die [Tests](../../tests/test_policy.py). Die Befehle im PDF beziehen sich auf das ursprüngliche Paket. Für dieses Repository gelten die Aufrufe oben.
