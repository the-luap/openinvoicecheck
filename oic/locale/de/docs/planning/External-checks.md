# Prüfungen außerhalb der Anwendung

Halten Sie zu jeder Prüfung Quelle, Zeitpunkt und Ergebnis fest. Verwahren Sie vertrauliche Unterlagen im dafür vorgesehenen System. Ein Vermerk in OpenInvoCheck ändert weder die Bankantwort noch den Zahlungsstatus im ERP.

## Rechnungsprüfung

| Aufgabe | Vorgehen | Kontrolle |
|---|---|---|
| F01 · Bestellung oder Leistungsnachweis fehlt | Der Einkauf öffnet Bestellung und Liefernachweis im ERP. Käufer, Lieferant, Bestellnummer, Währung und fälligen Betrag abgleichen. | Lassen Sie die Leistung bestätigen, importieren Sie die neue Revision und öffnen Sie den Fall erneut. Ohne Bestätigung bleibt die Prüfung offen. |
| F02 · Neuer Lieferant | Der Einkauf prüft den Vertrag und die Firmendaten über eine unabhängige Quelle wie das [Registerportal](https://www.handelsregister.de/). | Stimmen Firma, Anschrift und direkter Zahlungsempfänger überein? Bei abweichendem Empfänger nach F09 vorgehen. |
| F03 · Versandweg oder Kontakt unbekannt | Der Einkauf vergleicht Absender, Domain und Versandweg mit der Vereinbarung oder einer bereits bestätigten Kontaktkarte. | Quelle und Ergebnis eintragen. Unerwartete Änderungen oder fehlende vereinbarte Signaturen klären. |
| F04 · Erste oder geänderte Bankverbindung | Die Buchhaltung ruft über die hinterlegte Nummer an. Siehe [Rückrufanleitung](#f04). | Alle Angaben mit dem aktuellen Entwurf vergleichen. Bei Änderungen auch den Gültigkeitsbeginn erfragen. |
| F05 · Empfänger bei der Bank prüfen | Bei konkreter Zahlungsabsicht die [Bankantwort prüfen](#f05). | Ergebnis, Zeitpunkt und Referenz festhalten. Ohne Ergebnis bleibt die Prüfung offen. |
| F06 · Unklarer Beleg | Die Buchhaltung öffnet das Original in einer geschützten Ansicht. Vergleichen Sie Empfänger, Betrag, Währung, Referenz und vollständige IBAN in PDF und XML. | Unlesbare Werte offenlassen. Bei einem fehlerhaften Beleg eine Korrektur anfordern. Bei widersprüchlichen Angaben nach F09 vorgehen. Verwenden Sie keine externen PDF-Konverter. |
| F07 · Zweitprüfung des Zahlungsentwurfs | Eine andere berechtigte Person öffnet den aktuellen Entwurf und die Bankanzeige selbst. Empfänger, IBAN, Betrag, Währung, Verwendungszweck und Zahlungs-ID vergleichen. | Tragen Sie die Angaben selbst ein. Bei abweichenden Werten oder neuer Version die Prüfung abbrechen. Die Zahlungsfreigabe bleibt im ERP. |
| F08 · Zahlungsjournal abgleichen | Die Buchhaltung sucht zuerst die Zahlungs-ID im ERP oder Bankjournal. Bei unklarem Status keinen neuen Auftrag erteilen. | Empfänger, vollständige IBAN, Betrag, Währung und eindeutige Journalreferenz abgleichen. Nur ein passender gebuchter Eintrag schließt den Fall. |
| F09 · Widerspruch oder Betrugsverdacht | Die Buchhaltung hält die Zahlung im ERP an, sichert das Original und informiert die zuständige Sicherheitsstelle. Bei bereits erteilter Zahlung sofort die Bank über den bekannten Kontakt erreichen. | Meldezeit und Referenz dokumentieren. Weitere betroffene Rechnungen prüfen. OpenInvoCheck kann keine Überweisung zurückholen. |
| F10 · Stammdaten ändern | Der Einkauf erfasst Grund, Quelle und Gültigkeit im ERP. Eine zweite berechtigte Person prüft die Änderung. | Höhere Revision importieren und prüfen, ob alte Nachweise noch gelten. Ein Rückruf zu einer Rechnung ändert keine allgemeinen Lieferantenfreigaben. |

<a id="f04"></a>
## F04 · Rückruf beim Lieferanten

1. Öffnen Sie die **Kontaktkarte des Einkaufs**. Die Telefonnummer muss schon vor dieser Rechnung festgestanden haben. Fehlt sie, fragen Sie beim Einkauf nach.
2. Lassen Sie sich über die bekannte Zentrale mit der Buchhaltung verbinden. Halten Sie die erwartete IBAN verdeckt.
3. Fragen Sie nach **IBAN, Kontoinhaber, Betrag und Rechnungsnummer**. Lesen Sie keine Werte vor. Bei einem Kontowechsel fragen Sie auch, ab wann er gilt.
4. Tragen Sie die Funktion der Kontaktperson und die Referenz aus dem Einkauf ein. Wählen Sie **Angaben vergleichen**.

Ist niemand erreichbar, lassen Sie den Fall offen. Bei Abweichungen halten Sie die Zahlung an und folgen F09. Ein erneuter Kontowechsel erfordert einen neuen Rückruf.

<a id="f05"></a>
## F05 · Bankantwort prüfen

1. Öffnen Sie das Bankportal über Ihren üblichen Zugang. Verwenden Sie den Empfänger aus der Bestellung und die vollständige IBAN des aktuellen Entwurfs. Lösen Sie für die Prüfung keine Zahlung aus.
2. Vergleichen Sie die angezeigten Daten mit Ihrer Anfrage. Übertragen Sie das tatsächliche Ergebnis und die Referenz aus dem Bankportal.
3. Öffnen Sie den Fall vor der Zweitprüfung erneut. Bei einem geänderten Entwurf oder abgelaufenen Ergebnis wiederholen Sie die Prüfung.

| Anzeige | Nächster Schritt |
|---|---|
| Übereinstimmung | Die übrigen Prüfungen fortsetzen. Für das erste Konto brauchen Sie einen unabhängigen Nachweis. |
| Nahezu übereinstimmend | Namen und rechtliche Identität mit dem Einkauf klären. |
| Keine Übereinstimmung | Zahlung anhalten und nach F09 vorgehen, auch nach positivem Rückruf. |
| Prüfung nicht möglich | Ursache klären und erneut prüfen, sobald der Dienst wieder erreichbar ist. |
| Antwort steht aus | Vor einem neuen Versuch den Stand der ursprünglichen Anfrage prüfen. |

## Betrieb

| Aufgabe | Vorgehen | Kontrolle |
|---|---|---|
| B01 · Host und Softwarestand | Der Betrieb prüft den Quellstand, baut beide Images und dokumentiert Versionen, Abhängigkeiten und Kapazitäten. | Konfiguration, Dienststatus, Isolation und Speicherwarnungen testen. Vorherige Images aufbewahren. |
| B02 · DNS und TLS | Die IT richtet internes DNS, TLS und Reverse Proxy ein. Eingehende Weiterleitungsheader ersetzen und Uploads begrenzen. | Zertifikatskette prüfen. Zugriffe über einen falschen Hostnamen oder direkt von außen müssen scheitern. |
| B03 · Anmeldung und Berechtigungen | Die Identitätsverwaltung registriert die Rücksprungadresse und weist persönliche MFA-Konten den Rollengruppen zu. | Fehlende MFA, falschen Aussteller, fehlende Gruppe, Rechteentzug und Sitzungsablauf testen. Getrennte Konten für die Zweitprüfung verwenden. |
| B04 · ERP-Export | Der Einkauf stellt einen lesenden Bestellexport mit Nachweisen und fortlaufenden Revisionen bereit. | Gültige Datei zweimal einspielen, dann eine fehlerhafte letzte Zeile testen. Teilimporte ausschließen und Revision mit dem ERP vergleichen. |
| B05 · Daten und Schlüssel | Betrieb und Datenschutz regeln getrennte Ablage, Zugriffsrechte, Protokolle und Aufbewahrung. | Mit einem unberechtigten Konto testen, Protokolle auf vertrauliche Inhalte prüfen und den Zugriff auf die Sicherung kontrollieren. |
| B06 · Wiederherstellung | Der Betrieb sichert Datenbank und signierten Prüfpunkt. Die Schlüssel getrennt verwahren. | Sicherung isoliert einspielen und Originale sowie Ereignisketten prüfen. Dauer, Datenstand und Abweichungen dokumentieren. |
| B07 · Updates und Ausfälle | Der Betrieb hält Importe und Abfragen an, erfasst offene Arbeiten und plant ein Wartungsfenster. | Nach dem Neustart Anmeldung, Testbeleg und Journal prüfen. Bei Fehlern die Wiederherstellung im Betriebsleitfaden beachten. |
| B08 · Optionale Verbindungen | IT und Fachbereich genehmigen Testzugänge, Datenübermittlung und Vertrauensanker. | Erfolgsfall, Ausfall, veraltete Daten und Rechteentzug nach der Anschlussanleitung prüfen. Fehlerhafte Verbindung abschalten. |
| B09 · Zahlungskontrollen im ERP | Die ERP-Verantwortlichen erfassen alle Zahlungswege einschließlich manueller Dateien und Notfallverfahren. | Umgehungen und parallele Wiederholungen im Testsystem prüfen. Der Beobachtungsmodus verhindert keine Zahlung. |
| B10 · Regel- oder Schlüsselwechsel | Der Betrieb dokumentiert Freigabe, Version, Auswirkungen und Rückkehr zur vorherigen Version. | Regressionstests ausführen und offene Fälle neu bewerten. Prüfen, dass veraltete Nachweise nicht erneut verwendet werden können. |
