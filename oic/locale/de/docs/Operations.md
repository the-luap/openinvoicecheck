# OpenInvoCheck (OIC) · Betrieb und Anleitung

**Entwicklungsstand 0.3 · Nur für Testdaten.** Diese Version gibt keine Zahlungen frei. Alle Hinweise und Reservierungen sind lokal. Das ERP bleibt bedienbar. Der Beobachtungsmodus verhindert keine Zahlung im Bankportal.

## 1. Demo auf einem Rechner starten

Voraussetzungen sind Docker mit Compose v2, eine POSIX-Shell und OpenSSL. Für den ersten Build werden Python-Pakete, Container-Basisimages und die mit SHA-256 fixierten KoSIT- und Mustang-Artefakte abgerufen. Der Parser läuft anschließend ohne Netzwerk.

```sh
./start.sh
./ops/oic status
```

Die im Terminal ausgegebene Adresse öffnen. Bei belegtem Port mit `OIC_PORT=8847 ./start.sh` starten. Ein erneuter Start führt Migrationen aus und erhält die Daten. Zum Anhalten `./ops/oic stop` verwenden. Die Demo hat frei wählbare Rollen. Den Port ausschließlich an Loopback belassen. Keine Weiterleitung ins Netz einrichten.

### Den ersten Fall durchspielen

1. **Buchhaltung** wählen. Akte RE-1042 öffnen. Der Banktreffer stammt aus Testdaten. „Warum dieses Ergebnis?“ erklärt den fehlenden Nachweis. Die Übungsdaten stehen in der Akte.
2. **Rückruf erfassen** wählen. Bei älteren Installationen den Lieferanten aus den Übungsdaten der Akte übernehmen. Für die Simulation die vollständige Test-IBAN `DE89370400440532013000`, North Mill Paper KG, 3280,00 EUR, RE-1042, Funktion „Buchhaltung“ und Kontaktreferenz EK-51 eintragen. Im echten Prozess dürfen die Angaben ausschließlich aus dem unabhängigen Gespräch stammen.
3. **Wechseln** und „Zweitprüfung“ wählen. Akte erneut öffnen. Die Person prüft die Bankanzeige selbst. In der Demo die sichtbaren Testwerte einschließlich Zahlungs-ID und Referenz RE-1042 vergleichen. Das Ergebnis samt fiktiver Referenz dokumentieren.
4. Zur **Buchhaltung** zurückkehren. „Journal abgleichen“ erfasst einen beobachteten Ausgang. Erst „Gebucht“ mit übereinstimmenden Daten und eindeutiger Journalreferenz schließt die Akte. Eine abgeschlossene Akte erscheint im Filter „Abgeschlossen“. Der führende ERP-Stamm bleibt unverändert.
5. Als Gegenprobe kann vor dem Journalabschluss die Test-IBAN in „Entwurf ändern“ auf `DE12500105170648489890` gesetzt werden. Der Widerspruch zum Beleg sperrt den Entwurf. Die alten Vermerke bleiben im Verlauf und sind für diesen Entwurf unwirksam.

Bei älteren Demodaten sind die Vermerke ggf. bereits abgelaufen. Einen aktuellen Bankbefund erneut dokumentieren. Die voreingestellte Gültigkeit beträgt 24 Stunden für die manuelle Bankbeobachtung und sieben Tage für einen Rückruf. Das sind Testannahmen, die der Betreiber vor einem Pilotbetrieb fachlich festlegen muss.

## 2. Belege und Bestelldaten

**Einkauf.** Im Eingang die Vorlage laden. Die Datei enthält eine Zeile je Bestellung. Spalten und Reihenfolge entsprechen [orders.csv](../../../../examples/orders.csv). UTF-8 und Semikolon verwenden. Betrag ohne Tausendertrennzeichen. Der Import erwartet einen unabhängig gepflegten Bestellstamm mit positivem Betrag und eindeutiger Revisionsnummer. Die Vorschau verändert keine Daten. Erst „Charge übernehmen“ ersetzt die aufgeführten Bestellungen in einer Transaktion. Fehlende Zeilen werden nicht gelöscht.

| Feld | Inhalt |
|---|---|
| order, supplier, amount | Interne Bestellnummer, rechtlicher Name und fälliger Vergleichsbetrag in EUR |
| received | yes für belegte Leistung oder no für offene Leistung |
| status | first für Erstkonto, contract für im Vertrag bestätigtes Konto, paid für freigegebenes und nachweislich verwendetes Konto, revoked für ein widerrufenes Konto |
| account, proof | Für first kein Bestandskonto. Sonst vollständige IBAN und eindeutige Referenz auf den unabhängigen Nachweis. Die Richtigkeit der ERP-Klassifikation muss der Einkauf absichern. |
| contact | Interne Referenz der bestätigten Kontaktkarte. Kein Kontakt aus der aktuellen Rechnungsnachricht. |
| itp, revision | yes bei vereinbartem ITP-Kanal, sonst no. Jede fachliche Änderung verlangt eine höhere positive Revision. |

**Buchhaltung.** [xrechnung.xml](../../../../examples/xrechnung.xml) ist der vollständige synthetische UBL-Testfall. Die verkürzte [invoice.xml](../../../../examples/invoice.xml) dient als Negativtest. Im „Eingang“ hochladen und nach der Verarbeitung „Status aktualisieren“ wählen. Die Bestellung 8053 ist in der Demo bereits vorhanden. Identische Eingänge werden wiedererkannt.

**Importordner.** Alternativ in das Volume des Workers zunächst eine temporäre Datei kopieren. Erst nach vollständiger Übertragung auf die endgültige Endung umbenennen. Die Eingangsdatei ist eine Arbeitskopie. Der Worker entfernt sie nach verschlüsselter Speicherung in PostgreSQL. Die unabhängige Originalablage behalten.

```sh
docker cp examples/xrechnung.xml oic-demo-worker-1:/inbox/beleg.tmp
docker exec oic-demo-worker-1 mv /inbox/beleg.tmp /inbox/beleg.xml
```

**Grenzen.** Der Parser verarbeitet unterstützte Einzelrechnungen in UBL und CII, PDF mit einer CII-Anlage sowie EML mit einem geeigneten Anhang. Bestellbezug, Fälligkeit, EUR und ein eindeutiges Konto sind für den strukturierten Pfad erforderlich. Rein visuelle PDFs werden manuell erfasst. Keine OCR. KoSIT prüft eigenständiges XML. Mustang prüft bei Hybridbelegen PDF/A-3, Metadaten und das XML-Profil EN 16931. Die formale Prüfung belegt keine Echtheit. Zahlungswerte auch in der sichtbaren PDF-Fassung prüfen. Das Programm erkennt nur einen Teil möglicher visueller Abweichungen. Bei fehlender Übereinstimmung „Widerspruch melden“. ITP benötigt das im Anschlussleitfaden beschriebene Austauschprofil. Ohne konfigurierte Vertrauensanker entsteht kein positiver Befund.

Bei einem Versionskonflikt wechselt die Akte zur erneuten Prüfung. Die abgewiesenen Werte wurden nicht gespeichert. Bei einem Parserfehler F06 öffnen und die Quelle prüfen. Nach technischer Korrektur „Erneut prüfen“ verwenden. Für einen geänderten Beleg eine neue Datei einreichen. Bei gleicher geschäftlicher Identität bleibt ein abweichender Inhalt zur Klärung gesperrt.

<a id="journal"></a>
### Zahlungsjournal abgleichen

Im Eingang als Buchhaltung die CSV aus dem ERP auswählen. Semikolon und UTF-8 verwenden. Die Kopfzeile lautet

```text
case_id;version;payment_id;reference;payee;iban;amount;currency;source;status
```

Akten-ID und aktuellen Prüfstand unter „Soll und Ist“ ablesen. Zahlungs-ID, Verwendungszweck, Empfänger, vollständige IBAN, Betrag und EUR müssen mit dem gegengeprüften Entwurf übereinstimmen. Als source die eindeutige Journalreferenz eintragen. Zulässige Statuswerte sind pending, booked, rejected und cancelled. Die Vorschau kontrollieren und „Journal verbindlich zuordnen“ wählen. Fehlerhafte Chargen werden vollständig zurückgewiesen. Vor einem erneuten Versuch den tatsächlichen Journalstand prüfen. Keine doppelte Zahlung auslösen.

## 3. Abgeschottetes Pilotprofil vorbereiten

Die optionalen Verbindungen sind in der lokalen Hilfe unter „Anschlüsse“ und im [Anschlussleitfaden](Connections.md) beschrieben. Die folgenden Schritte sind für die technische Abnahme mit Testdaten gedacht. Ein Produktivbetrieb erfordert die Freigabe durch den Betreiber. Das Profil nutzt getrennte Volumes und feste Identitäten über den eigenen OpenID-Connect-Anbieter.

```sh
export OIC_MODE=pilot
./ops/oic prepare
docker compose --env-file private/demo.env -p oic-demo build web
docker build -f Dockerfile.parser -t oic-parser:dev .
```

Für den Imagebau ohne Demo kann stattdessen `docker build -t oic-local:dev .` vor dem Parser-Build verwendet werden. Alle Befehle aus dem Projektstamm ausführen.

1. In `private/pilot.env` den exakten Käufernamen, den internen Hostnamen ohne Protokoll, die HTTPS-Issuer-URL und die Client-ID ergänzen. Das Client-Geheimnis separat in `private/pilot/oidc` ablegen. Dateien restriktiv schützen. Die Container-UID 10001 benötigt Leserechte für die eingebundenen Geheimnisse. Unter Linux gegebenenfalls gezielt über ACL gewähren.
2. Rücksprungadresse `https://<interner-host>/oidc/callback/` im Identitätsanbieter registrieren. Die signierten ID-Token müssen einen stabilen sub, den MFA-Nachweis amr mit mfa und die Gruppen OIC-Procurement, OIC-Accounts Payable, OIC-Reviewer oder OIC-Operations enthalten. Pro Person eine eindeutige Identität. Rechteentzug und Sitzungsablauf gesondert testen.
3. Internen Reverse Proxy mit TLS vor 127.0.0.1 Port 8846 betreiben. Host korrekt weitergeben, X-Forwarded-Proto am Proxy selbst auf https setzen, vom Client übermittelte Werte verwerfen. Maximale Uploadgröße begrenzen. Keine externen Zugriffe oder URL-Protokollierung von OIDC-Codes zulassen.
4. `./ops/oic check` prüft Konfiguration und Django-Einstellungen. `./ops/oic up` startet die lokale Installation. Anmeldungen, fehlende Rechte, TLS, Aufbewahrung, Backup und Wiederanlauf nach [B01 bis B10](planning/External-checks.md) prüfen. Die Betriebsansicht unterscheidet technische Ergebnisse von manuellen Vermerken.
5. Für die Demo in der Shell wieder `unset OIC_MODE` verwenden. Keine Übernahme der Demo-Volumes oder Testkonten.

Das Pilotprofil setzt HSTS für den konfigurierten Host. Django weist beim Deployment-Check auf fehlendes HSTS für Unterdomains und fehlendes Preload hin. Beide bleiben bei internen Testdomains bewusst aus. Vor einem Einsatz die TLS- und Domainstrategie mit dem Betreiber klären und alle Warnungen auswerten. Der automatische Start bricht bei Fehlern ab.

Die aktuelle Verteilung nutzt lokale Images. Vor einer Freigabe sind Images, Abhängigkeiten, Lizenzlage, Berechtigungen, Referrer- und Protokollkonfiguration und Updatepfad vom Betreiber zu prüfen. Deploymentversion und Images außerhalb der Anwendung aufbewahren. Noch kein signiertes Distributionspaket.

## 4. Sicherung, Wiederherstellung und Aktualisierung

Für die Skripte werden Bash und GnuPG benötigt. Eine unabhängige starke Passphrase über eine für andere unlesbare Datei bereitstellen. Das Passwort, die Schlüssel des Anwendungsdienstes und die Sicherung an getrennten Orten verwahren. Das Beispiel nimmt eine bereits angelegte Passwortdatei an.

```sh
export OIC_PASSPHRASE_FILE=/geschuetzter/pfad/backup-passwort
./ops/oic audit
./ops/oic backup
./ops/oic rehearse backups/NAME.dump.gpg
```

- **Prüfpunkt.** Der Audit-Befehl liest Ereignisketten und verschlüsselte Originale erneut und signiert die aktuellen Endwerte mit Ed25519. Prüfpunkt und öffentlichen Schlüssel unabhängig in einem schreibgeschützten Archiv verwahren. Das lokale Prüfprotokoll allein schützt nicht vor einem Administrator mit Vollzugriff.
- **Sicherung.** Den Eingang und die optionalen Abrufe pausieren, wartende Aufgaben abschließen und während der Sicherung Änderungen ausschließen. Die Skripte sichern die Datenbank inklusive verschlüsselter Originale als verschlüsseltes PostgreSQL-Archiv. Schlüsseldateien, Pilotkonfiguration, aktuelles Release und noch nicht verarbeitete Eingänge getrennt sichern. In der Demo liegen Anwendungsschlüssel im Volume oic-demo_state. Ohne Schlüssel ist eine Wiederherstellung unmöglich.
- **Probe.** Der Befehl rehearse testet die Sicherung in einer kurzlebigen separaten Datenbank ohne externes Netzwerk. Er benötigt weiterhin die passenden Installationsschlüssel und aktuell höchstens 1 GiB Datenbankplatz im temporären Dateisystem. Die Probe verifiziert automatisch die Signatur der gleichnamigen JSON-Datei, die Kettenendwerte und die Anzahl der Originale. Beide Dateien zusammen bereithalten. Den Journalstand zusätzlich vergleichen. Zeit und Ergebnis bei B06 erfassen. Der laufende Datenbestand bleibt unverändert.
- **Aktualisierung.** Vorher Sicherung und Probe durchführen. Alte Image-IDs sichern, alte Dienste stoppen, neue geprüfte Images bauen und neu starten. Migrationen, Anmeldung, Testbeleg und Journal prüfen. Bei Fehlern Eingang geschlossen lassen. Nur bei kompatiblem Schema vorherige Images einsetzen. Andernfalls in einer separaten Umgebung aus Sicherung und passenden Schlüsseln wiederherstellen und nachträgliche Journalereignisse abgleichen. Eine Umschaltung muss der Betreiber freigeben.

## 5. Schnittstellen und Pilotgrenzen

[OpenAPI-Beschreibung](../../../../docs/openapi.json). Die lokale API nutzt die angemeldete Sitzung. Für POST sind CSRF-Token und Idempotency-Key erforderlich. Pro geänderter Eingabe einen neuen Schlüssel senden. Bei HTTP 409 Akte erneut abrufen. Eine wiederholte Antwort dokumentiert die damalige Operation. Vor Entscheidungen den aktuellen Status lesen.

Die Reservierung ist eine Simulation. Sie erzeugt keinen Zahlungsauftrag und kann das ERP nicht blockieren. Bankbefunde werden manuell erfasst oder bei aktiviertem Anschluss ausdrücklich angefordert. Journalereignisse können per CSV oder einzeln erfasst werden. Postfach-, Bank- und ERP-Livezugänge sowie ITP-Vertrauensanker sind nicht Bestandteil der Demo. Für die Freigabe gelten zusätzlich die Abnahmekriterien im [Implementierungsplan](Implementation.md).

## Umstieg auf die zweisprachige Version

Vor dem Update die Sicherung prüfen und alte Dienste anhalten. Die oben genannten englischen Gruppennamen beim Identitätsanbieter einrichten und die API-Clients mit der aktuellen OpenAPI-Beschreibung abgleichen. Rollen, Statuswerte und Prüfwege werden bei der Migration umgestellt. Signierte Ereignisse und Benutzerkennungen bleiben unverändert.

Die Startskripte übernehmen das bisher erzeugte Datenbankpasswort in die geschützte Datei `private/demo-db/password` oder `private/pilot-db/password`. Verzeichnis nur für den Eigentümer zugänglich halten und die Zugangsdaten gesondert sichern. Bei abweichenden Werten die ursprünglichen Zugangsdaten wiederherstellen, bevor die Dienste starten.
