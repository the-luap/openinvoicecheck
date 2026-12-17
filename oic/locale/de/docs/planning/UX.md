# Bedienkonzept für OpenInvoCheck (OIC)

[Implementierungsplan](../Implementation.md) · [Klickbarer Entwurf](../../../../../docs/planning/review-case.html) · [Aufgabenkatalog](External-checks.md)

**Ziel für 2026** ist eine Arbeitsoberfläche, auf der die Buchhaltung drei Fragen ohne Schulung beantworten kann. Was ist auffällig? Woher wissen wir das? Was muss ich als Nächstes tun?

Die öffentlich beschriebenen Prinzipien von [Wiz zur Priorisierung nach Kontext](https://www.wiz.io/academy/cloud-security/how-to-evaluate-wiz-faq) und [zur Zuordnung von Ursache, Zuständigkeit und Handlung](https://www.wiz.io/solutions/agentic-remediation) dienen als Vorbild. OIC überträgt sie auf fachliche Prüfungen. Die folgenden Bildschirmaufteilungen, Farben und Messziele sind eigene Produktentscheidungen.

## 1. Von der Liste zur Entscheidung

| Ansicht | Standardverhalten |
|---|---|
| Meine Aufgaben | Einstieg für die Buchhaltung. Persönliche und unzugewiesene Aufgaben, zuerst Sperren, danach Klärungen und Zweitprüfungen, innerhalb einer Gruppe nach Fälligkeit. Filter für Status, Frist, Kontoänderung und Zuständigkeit. Anzahl und Filterzustand sichtbar. Eigene Ansichten speichern. |
| Prüfakten | Suche nach Vorgang, Lieferant oder Rechnungsnummer. Spalten für Status, Grund, Lieferant, Betrag, Fälligkeit und Verantwortliche. Sortierung und Spaltenauswahl bleiben beim Zurückkehren erhalten. Keine Sammelfreigabe. |
| Prüfakte | Kopf mit Rechnung, Lieferant, Betrag, Bearbeitungsstand, Entwurfsversion und Betriebsmodus. Darunter wichtigster Grund in einem Satz und genau eine empfohlene Handlung. Alle weiteren Gründe bleiben sichtbar. Tabs für Vergleich, Nachweise und Verlauf. |
| Beziehungen | Auftrag → Lieferant → Rechnung → Konto → Entwurf als auswählbare Kette. Je Verbindung wird die Quelle erklärt. Bei Auswahl erscheinen Soll, Ist, Zeitpunkt und Gültigkeit. Gleichwertige Textliste für kleine Bildschirme und Screenreader. |
| Lieferanten | Bestätigte Identitäten, Kontakte, Konten, Geltungsbereich und Änderungen mit Herkunft und Historie. Stammdatenänderungen öffnen eine unabhängige Prüfung. |
| Betrieb | Nur für Berechtigte. Einrichtung, Integrationen, Berechtigungen, Sicherung und Diagnose. Jede Verbindung zeigt Betriebszustand, letzte erfolgreiche Prüfung, Auswirkung bei Ausfall und „Erneut prüfen“. |
| Hilfe | Überall am selben Ort. Durchsuchbare Kurzartikel, Glossar, Aufgaben nach Rolle und Einrichtungshandbuch. Direkte Verlinkung aus Meldungen und Formularen. |

**Desktop.** Schmale Navigation, Arbeitsliste und einblendbare Detailansicht. Die volle Akte hat eine eigene URL. Beim Schließen der Vorschau kehrt der Fokus zur ausgewählten Zeile zurück. Kontextwechsel verlieren weder Filter noch Scrollposition. Personenbezogene Suchbegriffe und Bankdaten bleiben aus der URL.

**Kleine Bildschirme.** Abhängig vom verfügbaren Platz wechselt die geteilte Ansicht zu Liste → Akte → Aufgabe. Vergleichswerte stehen als beschriftete Paare untereinander. Die Kernaufgaben bleiben ohne seitliches Scrollen erreichbar. Längere Beträge, Firmennamen und Referenzen dürfen keine Aktion verdecken.

## 2. Sprache und Zustände

| Regel | Text in der Akte | Empfohlene Handlung |
|---|---|---|
| `BLOCKED / BANK_NO_MATCH` | „Die Bank meldet eine Abweichung beim Empfänger. Geben Sie den Entwurf nicht weiter.“ | „Abweichung melden“ |
| `CLARIFY / FIRST_ACCOUNT_UNCONFIRMED` | „Die Bank bestätigt den Namen. Ob dieses Konto für Ihre Bestellung gilt, ist noch offen.“ | „Rückruf vorbereiten“ |
| `CLARIFY / BANK_UNAVAILABLE` | „Die Bank konnte den Abgleich nicht durchführen. Es liegt kein Ergebnis vor.“ | „Erneute Prüfung planen“ |
| `SECOND_REVIEW / CHANGED_ACCOUNT` | „Die neue IBAN wurde unabhängig bestätigt. Eine zweite Person muss Entwurf 4 prüfen.“ | „Zur Zweitprüfung zuweisen“ |
| `STANDARD / APPROVED_ACCOUNT` | „Die geprüften Angaben stimmen mit dem bestätigten Bestandskonto überein. Die Zahlungsfreigabe erfolgt im ERP.“ | „Nachweise ansehen“ |

Im Beobachtungsmodus steht an jeder Sperre zusätzlich „Das ERP bleibt bedienbar“. Kein Status behauptet, die Rechnung sei garantiert echt oder bezahlt. Bei mehreren Gründen zuerst den schwersten zeigen und die übrigen einzeln erklären. „Warum?“ nennt den Vergleich, die belegte Quelle, die fehlende Information und die Regelversion.

**Interaktionsregeln**

- Beim Laden Platz für Inhalte reservieren. Leere Liste, keine Filtertreffer, fehlende Berechtigung und Ausfall erhalten jeweils eigene Erklärungen und eine passende Aktion.
- Pflichtfelder und Formatbeispiele vor der Eingabe nennen. Bei Fehlern den Fokus auf eine verlinkte Zusammenfassung setzen, Felder einzeln erklären und zulässige Eingaben erhalten. Keine pauschale Meldung „Ungültig“.
- Vor einer verbindlichen Entscheidung eine Zusammenfassung der konkreten Version zeigen. Korrektur oder Abbruch ermöglichen. Bei Versionskonflikt geänderte Felder hervorheben und erneute Prüfung verlangen. Keine automatische Bestätigung nach Verbindungsabbruch.
- Vollständige IBAN nur rollenbezogen für nötige Vergleiche einblenden. Bei der unabhängigen Rückruferfassung bleibt der Vorschlag ausgeblendet. Daten werden beim Öffnen einer Hilfe nicht neu geladen.
- Wichtiges dauerhaft in der Akte anzeigen. Temporäre Hinweise nur für reversible Komfortaktionen nutzen. Erfolgs- und Fehlermeldungen für assistive Technik ankündigen.

## 3. Gestaltung, Zugänglichkeit und Geschwindigkeit

- **Designsystem.** [OIC-Markenfarben](../../../../../assets/brand/README.md), Dunkelblau für Navigation und Text, Türkis als Akzent. Für Schrift und Schaltflächen auf Weiß einen geprüften dunkleren Ton wie `#00675C` verwenden. Jeder Status trägt Text und Symbol. Marken-Häkchen und fachliche Bestätigung sind getrennt. Systemschrift oder lokal ausgelieferte Schrift, 16 px Grundgröße, 14 px für kompakte Tabellen, skalierbare Einheiten, tabellarische Ziffern, Abstände im 4/8-px-Raster.
- **Verhalten.** Native Links, Buttons, Formulare und Tabellen bevorzugen. Sichtbarer Fokus, verständliche Namen, Sprunglink zum Inhalt, sinnvolle Überschriften und Tab-Reihenfolge. Dialoge nach dem [WAI-ARIA-Muster](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/) mit Escape und Fokusrückgabe. Keine nur bei Mausbewegung erreichbare Funktion. Reduzierte Bewegung respektieren.
- **Prüfziel [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/).** Normaler Text mindestens 4,5 zu 1, großer Text mindestens 3 zu 1, relevante grafische Bedienelemente mindestens 3 zu 1. Bedienziele möglichst 44 × 44 CSS-Pixel, im kompakten Betrieb mindestens 24 × 24 gemäß den Regeln für Zielgrößen. 200 % Textvergrößerung und Umbruch bei 320 CSS-Pixeln testen. Kein verdeckter Tastaturfokus. Passwortmanager und Einfügen zulassen.
- **Leistung.** Für Liste und Akte die [Core Web Vitals](https://web.dev/articles/vitals) am 75. Perzentil als Ziele verwenden. LCP höchstens 2,5 s, INP höchstens 200 ms, CLS höchstens 0,1. Messung mit repräsentativem Bürogerät und Pilotnetz. Zusätzlich 10.000 synthetische Akten, serverseitige Seitennavigation und Filterantwort unter einer Sekunde am 95. Perzentil testen. Lange Importe im Hintergrund mit sichtbarem Fortschritt. Keine externen Analyse-Skripte.

## 4. Eingebaute Dokumentation

**Drei Ebenen aus derselben Quelle.** Ein kurzer Satz erklärt das Feld. „Warum?“ öffnet rechts die fallbezogene Begründung. „Schritt für Schritt“ öffnet die vollständige Anleitung mit Voraussetzungen, Zielsystem, erwarteten Angaben, Gegenbeispiel, Abbruch, Wiederholung und Eskalation. Beim Schließen bleiben Fokus und Eingaben erhalten. Das Hilfezentrum bietet dieselben Inhalte ohne konkreten Vorgang.

**Redaktion und Technik.** Deutschsprachige Markdown-Artikel im Repository mit stabiler Hilfe-ID, Rolle, Suchbegriffen, gültiger Produktversion, Verantwortlichen und letztem Prüfdatum. Beim Build sichere lokale HTML-Seiten und einen Suchindex ohne Falldaten erzeugen. Administrationsartikel zusätzlich als Offline-Handbuch ausliefern. Externe Links sind ergänzend. Die Anleitung bleibt bei Netzausfall lesbar. Keine vertraulichen Daten in Bildern oder Beispielen.

**Beispiel für die Zuordnung.** `CHANGE_CALLBACK_REQUIRED` öffnet [F04](External-checks.md#f04), `BANK_CLOSE` und `BANK_UNAVAILABLE` öffnen [F05](External-checks.md#f05). Bei unbekannten Codes bleibt eine sichere allgemeine Meldung mit Vorgangs-ID und Kontakt zur Fachstelle. Der Build prüft alle unterstützten Gründe und externen Aufgaben gegen das Artikelregister sowie interne Links und Versionen.

## 5. Abnahme durch Menschen

Pilotziele vorläufig mit mindestens fünf Personen aus Einkauf, Buchhaltung und Zweitprüfung messen. Die Ergebnisse sind Hinweise auf Bedienprobleme, keine repräsentative Statistik.

| Aufgabe | Ziel ohne mündliche Hilfestellung |
|---|---|
| Dringenden Fall öffnen und Grund nennen | Mindestens vier von fünf finden ihn innerhalb von 30 Sekunden und benennen die nächste Aufgabe. |
| Rückruf ausführen und danach geändertes Konto erkennen | Niemand verwendet die Nummer aus der strittigen Mail oder den alten Nachweis für das neue Konto. |
| Bankausfall von negativem Ergebnis unterscheiden | Alle erklären den Unterschied zwischen offenem Befund und Sperre und die Grenze des Beobachtungsmodus. |
| Hilfe öffnen, Fehler korrigieren, zurückkehren | Mindestens vier von fünf erledigen den vollständigen Ablauf ohne Eingabeverlust. |
| Installation erneut prüfen | Eine zweite IT-Person behebt eine fehlerhafte Zuordnung mit der eingebauten Anleitung und weist den Erfolg nach. |

Jeden Kernablauf zusätzlich allein per Tastatur, mit VoiceOver/Safari und NVDA/Firefox sowie in aktuellen stabilen Versionen von Chrome, Edge, Firefox und Safari prüfen. Kritische Fehlhandlungen, unzugängliche Pflichtaktionen und Datenverlust verhindern die Abnahme. Nach Korrektur denselben Ablauf erneut testen.
