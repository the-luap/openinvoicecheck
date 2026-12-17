# Anschlüsse einrichten und prüfen

Die Demo verarbeitet ausschließlich Testdaten. In der Pilotinstallation sind die optionalen Anschlüsse zunächst ausgeschaltet. Es gibt keine Zahlungsanweisung und keine technische Sperre im ERP. Jede Aktivierung braucht einen benannten Verantwortlichen und einen kontrollierten Testzugang. Die Anmeldung über den eigenen Identitätsanbieter bleibt im Pilot verpflichtend.

## B08 · Vorbereitung durch den Betrieb

1. Im Projektstamm `OIC_MODE=pilot ./ops/oic prepare` ausführen. Die Anleitung „Betrieb und Anleitung“ beschreibt Host, Käufer, Schlüssel, Proxy und OIDC. Ein erneuter Aufruf ergänzt fehlende Dateien.
2. In `private/pilot/connections.json` nur die benötigten Abschnitte eintragen. Das leere Objekt `{}` schaltet alle optionalen Anschlüsse aus. Das Beispiel zeigt die Struktur. Die Platzhalter durch eigene Testwerte ersetzen. Zugangsdaten außerhalb des Repositorys verwahren und Leserechte auf Betrieb und Dienstkonto begrenzen.
3. `OIC_MODE=pilot ./ops/oic check` prüft die Syntax beim Laden der Anwendung. Die Erreichbarkeit und Rechte getrennt prüfen. Vor `OIC_MODE=pilot ./ops/oic up` den Zugriff auf die freigegebenen Testsysteme begrenzen. Der Dienst beginnt sofort mit den eingerichteten Lesezugriffen.
4. Bei Änderungen der Konfiguration die Pilotdienste mit `OIC_MODE=pilot ./ops/oic stop` stoppen und mit `OIC_MODE=pilot ./ops/oic up` neu starten. Beim Wechsel der Vertrauensanker offene Akten erneut aufrufen. Unter „Betrieb“ Zeitstempel und Fehler prüfen und bei B08 eine Ticketreferenz dokumentieren. Keine Schlüssel oder personenbezogenen Daten ins Ticket kopieren.
5. Bei Störungen den automatischen Eingang pausieren, laufende Abfragen prüfen und die letzte bestätigte ERP-Revision mit dem führenden System vergleichen. Bisherige Daten bleiben gespeichert. Bei eingerichtetem ERP-Abruf blockiert eine Fehlermeldung oder ein über zehn Minuten alter Abruf die Bankabfrage, Gegenprüfung, Reservierung und den Buchungsabschluss in OIC. Der letzte Import bleibt sichtbar. Bei unklarer Aktualität keine Übergabe. Zum Abschalten Abschnitt entfernen, neu starten und Rechte beim Anbieter entziehen.

```json
{
  "mail": {"host":"imap.example.invalid","user":"test","password":"PLATZHALTER"},
  "erp": {"url":"https://erp.example.invalid/oic/orders.csv","token":"PLATZHALTER"},
  "bank": {"key":"PLATZHALTER"}
}
```

## Postfach

Ein eigenes Postfach für Rechnungen mit ausschließlich lesendem IMAP-Zugriff über TLS an Port 993 bereitstellen. Die Anwendung liest INBOX mit BODY.PEEK und setzt keine Gelesen-Markierung. Sie prüft ungefähr jede Minute bis zu 20 neue Nachrichten. Beim ersten Start und nach Änderung der UIDVALIDITY beginnt der Abgleich bei der ältesten vorhandenen UID. Nur ein geeigneter Anhang pro Nachricht ist zulässig. Keine automatischen Antworten.

**Abnahme.** Eine Testmail mit einer XML-Rechnung bereitstellen. Eingang, unveränderte Markierung und genau eine Akte nach einem Neustart kontrollieren. Bei zwei Anhängen muss der Eingang einen Fehler zeigen. Nachrichten über 10 MB halten den Abruf vor dieser UID an. Die Nachricht im Quellsystem geschützt aus dem Ordner verschieben, den Eingang erneut prüfen und die Rechnung über einen geeigneten Weg nachreichen. Bei entzogenem Leserecht muss der Anschluss unter „Betrieb“ auffallen.

## B04 · ERP

Der Einkauf veröffentlicht eine lesende HTTPS-Adresse mit dem Inhalt der Bestellvorlage, maximal 2 MB. Ein eigenes Token mit Leserecht als Bearer verwenden. Die URL darf keine Zugangsdaten oder Suchparameter enthalten. Weiterleitungen werden abgelehnt. Alle fünf Minuten übernimmt die Anwendung erfolgreich geprüfte Chargen automatisch. Nur eine vorher freigegebene Quelle anschließen. Für einen interaktiven Vergleich die CSV-Vorschau im Eingang verwenden. Das Journal bleibt ein getrennter CSV- oder Einzelabgleich.

**Abnahme.** Erst eine identische Charge zweimal bereitstellen. Die Revision bleibt unverändert. Dann eine höhere Revision mit abweichender IBAN liefern und die Entwertung der Nachweise kontrollieren. Eine fehlerhafte letzte Zeile muss die gesamte Charge zurückweisen. Ein abgelaufenes Token muss eine Störung melden. Den letzten erfolgreichen Stand separat mit dem ERP vergleichen.

## F05 · Empfängerabgleich

Nur nach vertraglicher und betrieblicher Freigabe den Testzugang des [BAV-v4-Anbieters](https://developer.iban.com/bav-api) einrichten. Die Buchhaltung öffnet bei konkreter Zahlungsabsicht „Bankabgleich anfordern“, vergleicht den angezeigten ERP-Namen und die vollständige Entwurfs-IBAN und bestätigt die Übermittlung. Der Dienst erhält diese beiden Angaben und den API-Schlüssel. Kosten vorab klären. Der technische Dienststatus bestätigt nur die Verarbeitung der Warteschlange.

**Abnahme.** Ausschließlich mit vom Anbieter zugelassenen Testwerten einen Treffer, Teiltreffer, Negativbefund und Ausfall prüfen. Akte nach einigen Minuten erneut öffnen. Unvollständige Antworten oder abweichende Abfragedaten bleiben offen. Ein Negativbefund sperrt. Bei einem neuen Entwurf darf die alte Antwort nicht erscheinen. Einen unklaren Auftrag vor Wiederholung mit dem Anbieter abgleichen. Nach einem Prozessabbruch wird eine bereits gestartete Anfrage nicht automatisch erneut gesendet. Die Zweitprüfung muss die Anzeige weiterhin selbst abgleichen.

## ITP · Lokales Austauschprofil

Der Import verarbeitet direkt ausgestellte Einzelrechnungen nach [ITP Core -00, Abschnitte 7 und 11](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#section-11) mit eingebettetem XML oder PDF. Es gibt keine Abrufe aus Rechnungs-URLs. Das folgende eingeschränkte Profil benötigt einen separat kontrollierten Prüfdienst und unabhängig geprüfte Zuordnungen. Die öffentlichen Ed25519-Schlüssel werden als je 64 kleine Hexadezimalzeichen eingetragen. Die Beispielwerte sind Platzhalter.

```json
{
  "itp": {
    "verifier": "https://node.example.invalid/itp",
    "key": "HEXDESPRUEFSCHLUESSELS",
    "buyer": "PID-KAEUFER",
    "sellers": {
      "PID-LIEFERANT": {"name":"Example Works GmbH","key":"HEXDESLIEFERANTENSCHLUESSELS"}
    }
  }
}
```

- Eine Datei mit der Endung .itp oder .json enthält den Umschlag direkt oder ein Objekt mit den beiden Feldern `envelope` und `verification`. Der Umschlag enthält JCS-Payload, geschützte Ausstellersignatur und itp_evidence. Das Pilotprofil unterstützt Ed25519, ausschließlich die Rolle issuer und einen JWK-Fingerabdruck als kid. Der vollständige Originaleingang bleibt verschlüsselt erhalten.
- `verification` ist ein kompakter JWS des Prüfdienstes mit typ `itp-verification+jws`, alg Ed25519 und kid. Alle acht Ergebnisse müssen jeweils genau einmal vorliegen und pass melden. Der Dienst verantwortet insbesondere Teilnehmerdokumente, Widerruf, Transparenz, Statuskette und externe Nachweise.
- **Lokale Erweiterungen.** Der signierte Bericht benötigt zusätzlich `oic_bundle_digest`, ein SHA-256-Digestobjekt über den JCS-kodierten gesamten Umschlag, sowie `oic_key_bound_at`, den UTC-Zeitpunkt der unabhängig geprüften Schlüsselbindung. Zeitangaben enden auf Z. Die konservativen Pilotgrenzen sind 72 Stunden Mindestalter bei Prüfung und weniger als 24 Stunden Berichtsalter. Bei Ablauf einen frischen Bericht zum identischen Beleg importieren.
- **Abnahme.** Den Testlauf `python manage.py test oic.quality.test_itp` in der Entwicklungsumgebung ausführen. Für die Abnahme des Prüfdienstes einen eigenen signierten Testbericht und einen veränderten Betrag importieren. Falsche Signaturen oder widersprüchliche Beträge müssen sperren. Fehlende Berichte bleiben offen. Eine ungültige Signatur darf durch erneuten Import als XML nicht verschwinden.
- Dieses Profil ersetzt keine eigenständige vollständige ITP-Verifikation. Delegierte Aussteller, entfernte Dokumente und private Kontoatteste werden nicht positiv ausgewertet. Für ein neues Konto bleibt die unabhängige Bestätigung nötig.

## ZUGFeRD und Sichtprüfung

Der netzlose Parser prüft eine einzelne factur-x.xml im CII-Format mit [Mustang 2.27.0](https://github.com/ZUGFeRD/mustangproject/releases/tag/core-2.27.0). PDF/A-3, PDF-Metadaten, XML-Profil EN 16931 und Gesamtergebnis müssen gemeinsam bestehen. Der installierte Validator verwendet die mitgelieferten ZF-2.6-Regeln. Eine separate versionsgenaue Abnahme aller früheren Profile steht aus. Fehlende Bestellbezüge, Fälligkeit oder eindeutige Bankangaben verhindern die strukturierte Übernahme. Die Buchhaltung vergleicht immer auch sichtbare Empfänger-, Betrags- und Kontoangaben. Abweichungen über „Widerspruch melden“ dokumentieren.

## Pilotbericht

Wöchentlich kontenübergreifend und auch im Regelprozess Stichproben ziehen. Die Zweitprüfung wählt in der Akte „Stichprobe bewerten“ und hinterlegt die Referenz zum Vergleich mit dem bisherigen Prozess. Jede Bewertung gilt für genau einen Prüfstand. Bei übersehener kritischer Abweichung die Beobachtung anhalten, die betroffenen Rechnungen unabhängig prüfen und einen Vorfall dokumentieren. Die Bewertung ändert keine Fallentscheidung.
