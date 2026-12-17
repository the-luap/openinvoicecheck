# Externe Prüfungen und eingebaute Anleitungen

[Implementierungsplan](../Implementation.md) · [Bedienkonzept](UX.md) · [Beispielakte](../../../../../docs/planning/review-case.html)

**Produktanforderung für OpenInvoCheck (OIC).** Jeder Arbeitsschritt außerhalb der Anwendung wird als Aufgabe mit Zuständigkeit, Anleitung, Nachweis und Rückweg abgebildet. Der Katalog beschreibt die geplante Funktion. Die Mustertexte für Rückruf und Bankportal können als erste Hilfeartikel übernommen werden.

## 1. Wie eine Aufgabe funktioniert

1. **Vorbereiten.** OIC nennt Anlass, zuständige Rolle, benötigten Zugang, zulässige Quelle, übermittelte Daten, erwartetes Ergebnis und sichere Alternative bei fehlendem Zugang. Ziele kommen aus der freigegebenen Konfiguration. Keine Links, Rufnummern oder QR-Codes aus einer verdächtigen Rechnung als vertrauenswürdigen Kontakt anbieten.
2. **Ausführen.** „Anleitung öffnen“ zeigt nummerierte Schritte direkt neben dem Fall. „Im externen System öffnen“ kennzeichnet Ziel und neuen Tab. Keine Belegdaten in URL oder Referrer. „Später fortsetzen“ speichert Entwurf, Zuständigkeit und Wiedervorlage serverseitig. Nach Rückkehr aktuelle Version und Rechte erneut prüfen.
3. **Prüfen.** Ein technischer Test kann Erreichbarkeit, Rechte, Dateiformat oder Datenübereinstimmung prüfen. Eine menschliche Beobachtung braucht Quelle, Zeitpunkt, Rolle und Eingabe der tatsächlich festgestellten Werte. Ein erreichbares Bankportal belegt keinen Namenstreffer. Ein gespeicherter Gesprächsvermerk beweist keinen erfolgten Anruf.
4. **Entscheiden.** Serverseitig Ergebnis, Herkunft und Geltungsbereich prüfen. Die Aufgabe bleibt offen, wenn Angaben fehlen. Bei Widerspruch gilt die Fachregel. Bei technischer Störung erscheinen Fehlerkennung, Korrektur, „Erneut prüfen“ und Eskalation. Wiederholungen dürfen keine doppelte Übergabe auslösen.
5. **Nachhalten.** Vor Zweitprüfung, beim Wiederöffnen, bei Fristablauf und vor einer Übergabe prüfen, ob der Nachweis noch passt. Änderungen werden als neue Version protokolliert. Alte Nachweise bleiben nachvollziehbar. Ungültige Nachweise können keine aktuelle Freigabe tragen.

**Aufgabenstatus** sind „Offen“, „In Bearbeitung“, „Wartet extern“, „Zur Gegenprüfung“, „Bestätigt“, „Widerspruch“ und „Abgelaufen“. „Nicht erforderlich“ ist nur mit dokumentierter Regel und passendem Fall zulässig. Keine frei anklickbare Erledigt-Checkbox für sicherheitsrelevante Aufgaben. Die Akte behält ihre eigene fachliche Route.

**Daten je Aufgabe** sind stabile ID, Art, Auslöser, Rolle, verantwortliche Person, Vorgangs- oder Installationsversion, Ursprungsgruppe, Quellenreferenz, Prüfart, beobachtete Werte, Ergebnis, geprüfter Umfang, Zeit, Gültigkeit, Wiedervorlage, Gegenprüfung und Hilfeversion. Sensible Felder sind verschlüsselt und rollenabhängig sichtbar. Ein kurzer Verweis auf einen geschützten Beleg genügt, wenn die Prüfaussage so nachvollziehbar ist. Keine Gesprächsmitschnitte, Passwörter oder pauschalen Portal-Screenshots verlangen.

## 2. Fachliche Aufgaben

| ID und Anlass | Anleitung für die verantwortliche Rolle | Was OIC prüft und wie es weitergeht |
|---|---|---|
| F01 · Bestellung oder Leistung fehlt | Einkauf öffnet das ERP über den bekannten Zugang. Bestellung, Käufer, Lieferant, offenen Betrag und Wareneingang oder Leistungsbestätigung anhand interner Referenzen ermitteln. | ERP-ID, Revision und quittierte Leistung mit der Akte vergleichen. Nur aus der Rechnung übernommene Referenz genügt nicht. Fehlende Leistung offen halten, echter Widerspruch sperrt. |
| F02 · Lieferant neu | Einkauf ermittelt Firma, Sitz und Registerbezug über das [Registerportal](https://www.handelsregister.de/) oder den unabhängig verifizierten Vertrag. Bei Bedarf [VIES](https://europa.eu/youreurope/business/finance-and-tax/vat/check-vat-number-vies/index_de.htm) ergänzend nutzen. | Datensatz und Abrufzeit erfassen, Kennung gegen Bestellung prüfen. Fehlender eindeutiger Registerbezug führt zur manuellen Identitätsklärung. Steuerabfrage allein bestätigt kein Konto. |
| F03 · Versandweg oder Kontakt unbekannt | Einkauf vergleicht Adresse, Domain und beauftragten Versanddienst mit älteren Vereinbarungen. Rufnummer aus bestätigter Kontaktkarte oder unabhängig zustande gekommenem Vertrag beziehen. | Herkunftsgruppen mit eingegangener Nachricht vergleichen. Identische Quelle ablehnen. Bei unbekanntem Kanal nur das belegte Ersatzverfahren für diesen Vorgang zulassen. Aktiver Widerspruch sperrt. |
| F04 · Erstkonto ohne unabhängigen Nachweis oder Kontowechsel | Buchhaltung folgt der [Rückrufanleitung](#f04). Bei Wechsel zusätzlich Geltungsbeginn und betroffene Rechnungen erfragen. | Alle Stellen und Entwurfsversion vergleichen. Bei Nichterreichen offen lassen. Bei Widerspruch sperren und F09 eröffnen. Bei Übereinstimmung alle übrigen Regeln neu bewerten. |
| F05 · Konkrete Zahlungsabsicht | Buchhaltung folgt der [Bankanleitung](#f05). Zweite Person prüft die Anzeige im Bankportal selbst. | Quelle und konkrete Entwurfsdaten prüfen. Teiltreffer, Ausfall oder fehlende Antwort offen halten. Negativer Treffer sperrt. |
| F06 · Beleg unklar | Buchhaltung nutzt eine geschützte Dokumentansicht. Bei Hybridbelegen strukturierte Daten neben sichtbarer Rechnung prüfen. Bei Bild-PDF Werte manuell erfassen und gegenlesen lassen. | Empfänger, vollständige IBAN, Währung, fälligen Betrag und Referenz vergleichen. Offene Lesefehler zur Sichtung, bestätigte Abweichung zur Sperre. Keine externen PDF-Konverter. |
| F07 · Zweitprüfung und letzter Entwurf | Andere berechtigte Person öffnet den tatsächlichen ERP-Entwurf und gegebenenfalls das Bankportal selbst. Empfänger, IBAN, Betrag, Währung und Referenz mit derselben OIC-Version vergleichen. | Identität, Rollen, Versionsstand, gültige Nachweise und noch offenen Posten prüfen. Änderung entwertet den Beschluss. Ohne verbindlichen ERP-Prüfpunkt bleibt die unabhängige Endkontrolle ausdrücklich Aufgabe des Betriebs. |
| F08 · Zahlungsjournal oder unklare Übergabe | Buchhaltung sucht zuerst die vorhandene Zahlungs-ID im ERP bzw. Bankjournal. Aktuellen Status und Referenz über lesenden Export übernehmen. | Offene, gebuchte, abgewiesene und stornierte Zahlungen unterscheiden. Bei unbekanntem Status keine erneute Übergabe. Nur eindeutiger Ausgang plus freigegebenes Konto begründet einen Bestand. |
| F09 · Widerspruch oder Betrugsverdacht | Buchhaltung stoppt die interne Weitergabe, prüft den Zahlungsstand über den etablierten Kanal und informiert zuständige Fach- und Sicherheitsstelle. Bei bereits ausgelöster Zahlung unverzüglich den vereinbarten Bankkontakt nutzen. | Fall, Meldezeit, Verantwortliche und Referenz dokumentieren. Eine Meldung hebt die Sperre nicht auf. Korrektur als neue Version prüfen. OIC kann keine Überweisung zurückholen. |
| F10 · Dauerhafte Stammänderung | Einkauf dokumentiert Umfang und Gültigkeit der neuen Beziehung. Zweite berechtigte Person vergleicht die Änderung im führenden ERP. | Alte und neue Revision vergleichen, Widerrufe erhalten, offene Entwürfe neu bewerten. Ein einmaliger Rückruf ändert keine allgemeine Lieferantenfreigabe. |

<a id="f04"></a>
## F04 · Ein Konto unabhängig bestätigen

**Warum sehe ich das?** Für diese Rechnung liegt eine neue Bankverbindung vor. Ein passender Name bei der Bank allein zeigt nicht, dass der Lieferant dieses Konto für Ihren Auftrag vorgesehen hat.

1. Öffnen Sie die bereits bestätigte Kontaktkarte im Einkauf. Prüfen Sie, wann und woher die Telefonnummer übernommen wurde. Falls sie nur aus der aktuellen Nachricht stammt, wählen Sie „Kontakt vom Einkauf anfordern“.
2. Rufen Sie die bekannte Zentrale an und lassen Sie sich mit der zuständigen Buchhaltung verbinden. Halten Sie die vorgeschlagene IBAN während des Gesprächs verdeckt.
3. Fragen Sie „Welche Rechnungsnummer, welchen Betrag und welchen vollständigen Kontoinhaber haben Sie für unsere Bestellung hinterlegt? Bitte nennen Sie die vollständige IBAN.“ Bei einem Wechsel zusätzlich fragen „Ab wann gilt diese Änderung und für welche Rechnungen?“
4. Tragen Sie die genannten Daten ohne Vorbelegung ein. Ergänzen Sie Herkunft der Nummer, Zeitpunkt und Funktion der Auskunftsperson. Wählen Sie „Angaben vergleichen“.
5. Bei Übereinstimmung zeigt OIC den nächsten offenen Schritt. Bei Nichterreichen wählen Sie „Rückruf erneut planen“. Bei abweichenden Angaben brechen Sie die Weitergabe ab und melden den Widerspruch.

**Kontrolle im Produkt.** Erwartete IBAN auch im zugänglichen Seitentext des Rückrufformulars verbergen. Vollständigkeit, Format, Prüfziffer, exakten Wert, Rechnungsbezug und aktuelle Version serverseitig prüfen. Keine automatische Korrektur abweichender Angaben. Die Auskunft ist ein manueller Nachweis. Die [Empfehlungen von Europol zum Rechnungsbetrug](https://www.europol.europa.eu/cms/sites/default/files/documents/6_invoice_fraud.pdf) begründen die unabhängige Kontaktwahl.

**Beispiel für einen Versionskonflikt.** „Der Rückruf galt für Entwurf 3. In Entwurf 4 wurde das Konto geändert. Bitte bestätigen Sie die neue Bankverbindung.“ Die bisherige Eingabe bleibt nur bei Entwurf 3.

<a id="f05"></a>
## F05 · Eine Bankantwort erfassen

**Wann ist das sinnvoll?** Erst wenn eine konkrete Zahlung vorbereitet wird. Verwenden Sie für den erwarteten Empfänger die bestätigten Bestelldaten und für das zu prüfende Konto die vollständige IBAN des betreffenden Entwurfs.

1. Öffnen Sie das Bankportal über Ihren üblichen Zugang. Prüfen Sie Zahlungsreferenz und Daten des ausgewählten Entwurfs.
2. Lesen Sie die Empfängerüberprüfung vor der Autorisierung. Lösen Sie für diese Prüfung keine Zahlung aus. Bietet das Portal die Prüfung in diesem Stadium nicht an, wählen Sie „Antwort steht aus“.
3. Übertragen Sie die angezeigte Antwort, Zeitpunkt und zulässige Referenz. Ein von der Bank vorgeschlagener anderer Name darf nicht automatisch zum erwarteten Namen werden.
4. Lassen Sie die zweite Person die Anzeige im Bankkanal selbst prüfen. Ist die Antwort dort nicht nachvollziehbar, bleibt die manuelle Gegenprüfung offen.

| Anzeige | Interner Befund | Auswirkung auf diesen Prüfschritt |
|---|---|---|
| Übereinstimmung | `MATCH` | Bei bestätigter Zuordnung ist dieser Vergleich erfüllt. Kontonachweis und andere Regeln bleiben erforderlich. |
| Nahezu übereinstimmend | `CLOSE` | Namen und Rechtsträger mit dem Einkauf klären. |
| Keine Übereinstimmung | `NO_MATCH` | Sperre auch nach positivem Rückruf. |
| Prüfung nicht möglich | `UNAVAILABLE` | Ursache zeigen und erneute Prüfung planen. |
| Antwort steht aus | `PENDING` | Im späteren Zahlungsschritt fortsetzen. |

Die Zuordnung ist eine [lokale Regel von OIC](../../../../../oic/policy.py). Hintergründe bietet die [Deutsche Bundesbank](https://www.bundesbank.de/de/aufgaben/unbarer-zahlungsverkehr/veroeffentlichungen/fragen-und-antworten-zu-echtzeitueberweisungen-und-empfaengerueberpruefung). Bankantwort und Zahlungsfreigabe werden getrennt geführt.

## 3. Einführung und Betrieb

Diese Anleitungen gehören sowohl in die Betriebsansicht als auch in das herunterladbare Releasepaket. Vor Installation und bei Ausfall müssen dieselben Schritte ohne laufende Anwendung verfügbar sein.

| ID und Zuständigkeit | Externe Handlung | Prüfnachweis und Verhalten bei Fehlern |
|---|---|---|
| B01 · IT, Host und Paket | Freigegebenes Release beziehen, Signatur mit unabhängig bezogenem Schlüssel prüfen. Unterstützte Containerumgebung, Speicher, Uhrzeit und Verzeichnisrechte bereitstellen. | Vorabtest vergleicht Signatur, Digests, Versionen, Zeit und Platz mit Releasevorgaben. Schreib-/Lesetest mit Testdatei. Bei Fehler konkrete Sollwerte nennen und Start des Pilotprofils verhindern. |
| B02 · IT, DNS und TLS | Internen Namen, Zertifikat, Proxy und zugelassene Ziele konfigurieren. Nur den internen Webzugang freigeben. | Aus dem Arbeitsplatznetz Namen, Zertifikatskette, Hostname und Ablauf prüfen. Datenbank und Parser dürfen von dort nicht erreichbar sein. Fehler mit Korrektur und Wiederholung anzeigen. |
| B03 · Identitätsverwaltung | OIDC-Anwendung mit exakter Rücksprungadresse einrichten. Gruppen zuordnen und MFA-Regel aktivieren. Zwei getrennte Fachkonten und ein unberechtigtes Testkonto bereitstellen. | Testanmeldung mit erwarteter Identität, Gruppen und nachweisbarer MFA. Abmeldung, Rollenentzug und verweigerten Zugriff testen. Ohne belastbare Zuordnung keine Freigaberolle. |
| B04 · ERP-Verantwortliche | Lesende Exporte für Lieferanten, Bestellungen, Konten, Entwürfe und Journal nach Muster konfigurieren. Geschützten Ordner festlegen, Dateien erst nach vollständig beendetem Export übergeben. | Vorschau für Trennzeichen, Zeichensatz, Dezimalwerte, Datumsformat, Pflichtfelder, IDs und Aktualität. Zeilenfehler mit Korrektur zeigen. Fehlerhafte Charge nicht teilweise anwenden. Erneuter Import bleibt idempotent. |
| B05 · IT und Datenschutz | Getrennte Schlüssel und Ablageorte, Aufbewahrung, Zugriffsgruppen und geschützten Prüfprotokollspeicher festlegen. | Proberolle darf nur vorgesehene Daten lesen. Signierten Prüfpunkt am getrennten Ziel rücklesen und prüfen. Bei Ausfall erkennbare Lücke melden und produktive Freigabefunktion aussetzen. |
| B06 · Betrieb, Sicherung | Datenbank, Originale, Konfiguration und Schlüsselzugriff konsistent sichern. Auf getrenntem Ziel ohne ausgehende Integrationen wiederherstellen. | Testakte entschlüsseln, Datensätze, Beleg-Hash, Journal und Auditstand vergleichen. Dauer und Datenstand gegen vereinbarte Ziele prüfen. Fehlender Rücksicherungstest blockiert Betriebsfreigabe. |
| B07 · Betrieb, Update und Ausfall | Wartungsfenster abstimmen, Importe anhalten und gesicherte Version notieren. Paket prüfen, Migration und Funktionstest ausführen. | Schema, Warteschlange und Referenzfall kontrollieren. Bei Fehler dokumentierte [Rückkehr zur Vorversion](../Implementation.md) verwenden. Buchhaltung bestätigt Journalabgleich vor Neustart. |
| B08 · IT und Fachverantwortliche, optionale Adapter | Postfach auf Leserechte beschränken, Bankdienst im Testzugang aktivieren oder ITP-Testumgebung separat bereitstellen. Berechtigungen bei Stilllegung entziehen. | Je Adapter eigene Anleitung, minimaler Test ohne Echtdaten, abgelaufene Berechtigung und Ausfall prüfen. ITP-Testanker in Produktion abweisen. Ohne sicheren Ersatzweg Aufgabe offen halten. |
| B09 · ERP-Verantwortliche, spätere Durchsetzung | Alle Übergabewege einschließlich manueller Exporte inventarisieren. Prüfpunkt im ERP-Testsystem verpflichtend konfigurieren. | Blockierten, geänderten und parallelen Export sowie Timeout testen. ERP muss Ablehnung selbst durchsetzen. Bei möglicher Umgehung weiterhin „Nur Beobachtung“ anzeigen. |
| B10 · Betrieb und Fachteam, Regel- oder Schlüsselwechsel | Herkunft und Gültigkeit prüfen, Änderung in Testumgebung erproben, getrennte zweite Zustimmung einholen. Vorgängerversion und Wiederanlauf dokumentieren. | Signatur, Revision, Gültigkeit, Rollen und betroffene Akten prüfen. Rückschritt oder Einzelzustimmung ablehnen. Bei Widerruf alte Nachweise neu bewerten. |

## 4. Lieferbedingung für neue Funktionen

Jede externe Abhängigkeit erhält vor Aktivierung eine ID und einen Artikel. Die automatisierte Prüfung vergleicht das Register aktiver Aufgaben und Fehlercodes mit den enthaltenen Hilfeartikeln. Für jede ID sind Erfolg, Nichterreichbarkeit, Widerspruch bzw. falsche Konfiguration, abgelaufener Nachweis und sichere Wiederholung nachzuweisen. Unpassende Fälle werden mit Begründung ausgenommen.

Ein manueller Abnahmetest ergänzt die Automatik. Eine Person ohne Vorwissen führt die Aufgabe anhand der ausgelieferten Anleitung aus, provoziert einen Fehler, korrigiert ihn und kehrt zum gleichen Vorgang zurück. Die Freigabe der Anleitung gehört zur jeweiligen Funktion.
