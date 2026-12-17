# Sichere Rechnungsprüfung mit ITP

**Technisches MVP-Konzept · Version 0.1 · 14. Dezember 2026**

**Einsatzbereich** Deutsche B2B-Einkäufe, EUR, SEPA-Überweisung, ein direkter Zahlungsempfänger. Eigenbetrieb pro Unternehmen. Die bestehende Buchhaltung behält die Zahlungsfreigabe. Der Pilot kann zunächst vollständig beobachtend laufen.

## 1. Was der erste Pilot leisten soll

Die Buchhaltung will erkennen, wenn eine plausible Rechnung zur falschen Zahlung führt. Der Lieferant darf sein bisheriges Rechnungsprogramm behalten. Er muss sich weder registrieren noch einen DNS-Eintrag setzen. Wenn seine Software bereits einen ITP-Nachweis erzeugt, kann der Empfänger diesen zusätzlich prüfen.

Der wichtigste Zeitpunkt ist die **Bestellung**. Der Einkauf hält vor dem Rechnungseingang fest, wen er beauftragt hat, über welchen Weg er mit der Firma in Kontakt steht und welche Angaben bereits unabhängig bestätigt sind. Fehlt diese Grundlage, kann die Software sie aus einer einzigen Nachricht nicht sicher rekonstruieren.

**Produktgrenze.** Ein unsignierter Anhang bleibt ohne kryptografischen Herkunftsnachweis. Die lokale Prüfung kann trotzdem feststellen, dass Auftrag, Leistung, Identität und Zahlungskonto unabhängig bestätigt wurden. Eine Bestätigung per Telefon gilt für den konkret besprochenen Vorgang. Sie ist keine ITP-Attestierung. Der Pilot erteilt keine Zahlungsaufträge.

**Schnelleinstieg.** Abschnitt 2 erklärt die Identitätsprüfung, Abschnitt 3 den Rückruf. Für die Implementierung behandeln die Abschnitte 4 bis 6 das Protokoll, die Systemarchitektur und die Entscheidungsregeln. In den Abschnitten 7 und 8 stehen Betrieb, Testfälle und Abnahmekriterien.

### Vier typische Erstkontakte

| Ausgangslage | Handlung beim Käufer | Aufwand für den Lieferanten |
|---|---|---|
| Auftrag, vereinbarter Versandweg und IBAN liegen in unabhängig bestätigten Vertragsdaten vor | Daten und Leistung abgleichen, aktuellen Banktreffer prüfen, erstmalige Kontonutzung im Vier-Augen-Prinzip bestätigen | Keine zusätzliche Aktion |
| Auftrag und Firma sind klar, die IBAN steht erstmals in der Rechnung | Bankabgleich mit dem erwarteten Empfänger, Rückruf über die bekannte Zentrale, danach Vier-Augen-Prüfung | Ein Gespräch |
| ITP-Umschlag, bestätigte Firmenidentität, gültiger Kontonachweis und Bestellung passen zusammen | Schlüsselalter, Status und aktuelle Bankantwort prüfen, Erstauszahlung persönlich kontrollieren | Keine Aktion pro Rechnung, sofern der Anbieter ITP bereits eingerichtet hat |
| Keine Bestellung, kein bestätigter Kontakt, alle Daten aus derselben Nachricht | Vorgang offenhalten, Bedarfsträger identifizieren, unabhängigen Kontakt aufbauen | Gegebenenfalls einmalige schriftliche oder telefonische Bestätigung |

### Was als unabhängige Quelle zählt

Ein Vertrag kann nur dann den Rückruf ersetzen, wenn seine Herkunft bereits überprüft wurde. Ein Vertrag im selben Mailverlauf, eine signierte Mail des möglicherweise übernommenen Kontos oder eine aus der ersten Rechnung automatisch angelegte Lieferantenkarte zählen dafür nicht. Eine übernommene Mailbox kann echte ältere Nachrichten enthalten. Nur eine schon zuvor geprüfte Vereinbarung oder ein separater Kontakt trägt die Freigabe. Pro Nachweis werden Quelle, Ursprungsgruppe, Zeitpunkt, Geltungsbereich und Prüfer gespeichert. Mehrere Angaben aus einer Ursprungsgruppe erhöhen die Vertrauensstufe nicht.

## 2. Die Zuordnung von Firma, Domain und IBAN

ITP nutzt eine Teilnehmerkennung (Participant Identifier, PID). Sie bezeichnet die beteiligte Partei im Protokoll. Eine PID ist erst belastbar, wenn ein akzeptierter Nachweis sie mit dem richtigen Schlüssel verbindet. Die lokale Lieferantenakte enthält zusätzlich den Bezug zum eigenen Auftrag.

Intern gibt es eine stabile, zufällige `supplier_id` je Rechtsträger und Käufer. Dazu kommen einzeln bestätigte Beziehungen. Eine Domain kann mehrere Gesellschaften bedienen. Eine Gesellschaft kann mehrere Domains, Schlüssel und Konten haben.

| Beziehung | Belastbarer Bezug | Was allein zu wenig ist |
|---|---|---|
| Auftrag → Firma | Bestellstamm, verifizierter Vertrag, bestätigter Einkaufskontakt | Bestellnummer im Anhang, existierendes Unternehmen |
| Firma → Rechtsträgerkennung | Registergericht, Registerart und Nummer bzw. EUID, optional LEI, abgeglichene USt-IdNr. | Firmenname, Logo, kopierte USt-IdNr. |
| Firma → Rechnungsdomain | Unabhängig vereinbarter Versandweg, bestätigter Rückruf, gültige organisationsgebundene Domainbestätigung | Impressum, TLS mit bloßer Domainprüfung, DNS, DKIM |
| Firma → Signaturschlüssel | Akzeptiertes ITP-Teilnehmerdokument nach Core §6.2 | Öffentlicher Schlüssel aus derselben Mail |
| Zahlungsempfänger → IBAN | Bankabgleich gegen vorab festgelegten Empfänger, gegebenenfalls ITP-Kontoattest | Prüfziffer, Bankleitzahl, öffentlicher Hash |
| Konkrete Forderung → zulässiges Zielkonto | Freigegebener Vertrag, unabhängige Bestätigung oder signierte Zahlungsanweisung mit passendem ITP-Kontoattest | Eine formal gültige IBAN oder ein passender Name |
| Beleg → Zahlung | Übereinstimmung von Empfänger, vollständiger IBAN, Betrag, Währung und Referenz im letzten Zahlungsentwurf | Prüfung ausschließlich beim Mail-Eingang |

### 2.1 Firma und Bestellung

1. Auftrag im eigenen ERP ermitteln. Die externe Bestellreferenz ist ein Suchhinweis. Käufer, erwarteten Lieferanten, offenen Auftragswert und Wareneingang oder Leistungsbestätigung separat vergleichen.
2. Falls Stammdaten fehlen, zeigt die Anwendung dem Einkauf eine Prüfliste. Bei eingetragenen Unternehmen Registerauszug über das [Registerportal](https://www.handelsregister.de/) prüfen. Gericht, Registerart, Nummer, Firma und Sitz protokollieren. Bei Einzelunternehmen ohne eindeutigen Registerbezug bleibt die manuelle Identitätsprüfung erforderlich. Keine automatische Ablehnung wegen fehlender USt-IdNr.
3. [VIES](https://europa.eu/youreurope/business/finance-and-tax/vat/check-vat-number-vies/index_de.htm) und das [BZSt](https://online.portal.bzst.de/SharedDocs/Leistungsbeschreibung/DE/gueltigkeit_einer_umsatzsteuer-identifikationsnummer_nach_18_e_UStG.html) liefern ergänzende Steuerprüfungen im jeweiligen Anwendungsbereich. Das reguläre BZSt-Bestätigungsverfahren für ausländische Nummern ist kein allgemeiner deutscher Firmenabgleich. Ein Ausfall bleibt unbekannt.
4. Eine deutsche EU-USt-IdNr. wird für den ITP-Vergleich ohne Länderpräfix abgebildet. So wird etwa aus der fiktiven Nummer `DE123456789` die PID `tax:DE:vat:123456789`. Das Umformatieren bestätigt keine Identität. Gemeinsame Steuerkennungen einer Gruppe reichen nicht als eindeutige Primärkennung. Andere PID-Typen nur über einen belegten Zusammenhang verknüpfen. [Core §4 und Anhang B](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#section-4)

### 2.2 Domain und Versandweg

- Vorab vereinbarte Domain in normalisierter ASCII-Form speichern. Den sichtbaren Absender, die authentifizierte Signaturdomain und die Antwortadresse separat anzeigen. Nur Ergebnisse des eigenen vorgeschalteten Mailservers auswerten. Kein pauschales Vertrauen in alle Absender eines Versanddienstleisters.
- Für einen Rechnungsdienstleister die Beziehung zwischen Firma, Dienst und konkreter Mandantenkennung oder Signaturschlüssel prüfen. Bei Sammeldomains wie Freemail keine unternehmensweite Bindung erstellen.
- Ein vorhandenes, gültiges qualifiziertes Website-Zertifikat (QWAC) mit eindeutiger Unternehmenszuordnung kann die Beziehung zwischen Firma und Webdomain stützen. Dies belegt weder die Berechtigung einer konkreten Mailbox noch die Freigabe eines Kontos. [eIDAS, Anhang IV](https://eur-lex.europa.eu/legal-content/DE/TXT/?uri=CELEX:02014R0910-20241018)
- Das Impressum dient zum Erkennen von Widersprüchen. Eine aus der verdächtigen Mail stammende Domain darf sich nicht selbst bestätigen. [DKIM nach RFC 6376](https://www.rfc-editor.org/rfc/rfc6376) liefert einen Bezug zur Signaturdomain.
- **Unbekannt bleibt unbekannt.** Eine valide ITP-Herkunft mit erwarteter Firmenkennung oder ein unabhängiger Rückruf zum konkreten Beleg kann eine unbekannte Maildomain für diesen Vorgang entbehrlich machen. Daraus entsteht keine dauerhafte Domainfreigabe. Eine aktiv widersprüchliche Domain wird als eigener Konflikt behandelt.

### 2.3 Konto und Zahlungsempfänger

**Den erwarteten Namen oder die erwartete Kennung aus der bestätigten Bestellung holen.** Damit lässt sich auch der Fall erkennen, in dem jemand Name und IBAN zugleich austauscht. Ausschließlich die zu prüfende IBAN stammt aus dem Beleg. Eine abweichende Zahlstelle wird im MVP angehalten, auch wenn sie ein seriöses Factoringunternehmen ist. Die Abtretung muss außerhalb dieses Standardpfads nachgewiesen werden.

1. Vollständige IBAN normieren, Länderformat und Prüfziffer validieren. Original zur Nachvollziehbarkeit aufbewahren. Auffällige Zeichen zur Klärung vorlegen.
2. Wenn Bankkanal und Empfängerbank dies unterstützen, die IBAN mit einer bereits verifizierten eindeutigen Kennung des Rechtsträgers abgleichen. Je nach Verfahren kommen insbesondere LEI, EUID oder Steuerkennung in Betracht. Verfügbarkeit je Bank und Zahlungsweg vorab testen. [EU 2024/886, Art. 5c Abs. 1 Buchstabe b der geänderten SEPA-Verordnung](https://eur-lex.europa.eu/eli/reg/2024/886/oj?locale=de)
3. Ansonsten den [Namensabgleich der Bank](https://www.bundesbank.de/dynamic/action/de/aufgaben/unbarer-zahlungsverkehr/veroeffentlichungen/fragen-und-antworten-zu-echtzeitueberweisungen-und-empfaengerueberpruefung/963980/fragen-und-antworten-zu-echtzeitueberweisungen-und-empfaengerueberpruefung-) verwenden. Ein Namenstreffer kann gleichnamige Firmen nicht sicher unterscheiden. Bei Namensgleichheit oder unklarer Rechtsform die Firma separat klären.
4. Bei echtem Zahlungswunsch die Antwort aus dem Bankportal im konkreten Vorgang erfassen. Später einen vertraglich angebundenen Dienst integrieren. Ein mögliches Beispiel ist [IBAN.com BAV v4](https://developer.iban.com/bav-api). Der Anbieter verlangt [Zahlungsabsicht](https://www.iban.com/verification-of-payee). Keine Massenabfragen ungeprüfter Maileingänge. Nur erwarteten Namen und IBAN an diesen Dienst geben. Ausfälle und Zeitüberschreitungen niemals in Treffer umdeuten.
5. Die Bankantwort an den geprüften Namen bzw. die Kennung, die vollständige IBAN, den Zahlungsentwurf, Quelle, Zeit und Gültigkeit binden. Bei Änderungen erneut prüfen. Ein manuell notiertes Ergebnis im Bankportal ist ein interner Prüfvermerk und muss als solcher sichtbar bleiben. Die zweite Person prüft die Bankanzeige selbst.

| Interner Befund | Beispiel BAV `name_match` | Folge |
|---|---|---|
| `MATCH` | `yes` | Kontoprüfung bestanden, andere Bedingungen gelten weiter |
| `CLOSE` | `partial` | Abweichung klären, niemals vorgeschlagenen Namen automatisch übernehmen |
| `NO_MATCH` | `no` | Zahlungsentwurf sperren und Ursache aufklären |
| `UNAVAILABLE` | `unavailable`, Fehler oder Timeout | Offene Prüfung, später neu abgleichen |
| `PENDING` | Noch keine Zahlungsabsicht oder Antwort | Prüfung bei der Zahlungsfreigabe fortsetzen |

Beim genannten Anbieter kann `valid=true` auch für einen Teiltreffer oder eine Antwort ohne Namensentscheidung stehen. Den fachlichen Ergebniswert und Fehlerstatus auswerten. Die bankseitige Prüfung vor Autorisierung bleibt bestehen.

## 3. Rückruf als definierter Arbeitsablauf

Der Lieferant braucht dafür weder Login noch App. Die Oberfläche zeigt zwei getrennte Felder für die vorgeschlagene und die unabhängig bestätigte Bankverbindung.

1. Rückrufziel aus einer bereits bestätigten Kontaktkarte, einem unabhängig zustande gekommenen Vertrag oder über den Einkauf ermitteln. Ist keine vertrauenswürdige Nummer verfügbar, kann der Einkauf die Verbindung über einen bekannten Ansprechpartner oder schriftlich über den verifizierten Firmensitz herstellen. Bis dahin bleibt die Rechnung offen. Keine Telefonnummer aus der strittigen Mail, ihrem Anhang oder der darin verlinkten Seite übernehmen. [Europol zu Rechnungsbetrug](https://www.europol.europa.eu/cms/sites/default/files/documents/6_invoice_fraud.pdf)
2. Über die bekannte Zentrale mit der Debitorenbuchhaltung verbinden lassen. „Wir prüfen die erste Rechnung zu unserer Bestellung. Bitte nennen Sie uns Rechnungsnummer, Betrag, den vollständigen Kontoinhaber und die vollständige Ziel-IBAN. Von welcher Adresse versenden Sie Ihre Rechnungen üblicherweise?“
3. Antworten zunächst ohne Anzeige der erwarteten IBAN erfassen. Die Anwendung vergleicht alle Stellen. Eine reine Ja-Antwort oder die letzten vier Stellen reichen nicht. Bei Widerspruch keine Freigabe.
4. Mitarbeiter, Zeitpunkt, Herkunft der Rufnummer, Funktion des Gesprächspartners, bestätigte Felder und Belegbezug dokumentieren. Eine zweite, getrennt angemeldete Person kontrolliert die Nachweise. Eine Domain wird nur bei ausdrücklicher Bestätigung und separater Freigabe für die Zukunft hinterlegt. Bei einem dauerhaften Kontowechsel ausdrücklich klären, ab wann und für welche Rechnungen die Änderung gilt.
5. Den Vorgang an Lieferant, Auftrag, Rechnungshash, Zahlbetrag, Empfänger und Konto binden. Änderungen machen die Freigabe ungültig. Eine spätere IBAN-Änderung benötigt im Pilot immer eine unabhängige Bestätigung. Neue und widerrufene Konten überschreiben nie die Historie.

Bei dauerhaft nicht möglichem Bankabgleich bleibt der Pilot auf Klärung. Ein erforderlicher betrieblicher Ausnahmeprozess liegt außerhalb seiner positiven Prüfaussage. Weder Zeitablauf noch ein Rückruf heben einen bestätigten Widerspruch automatisch auf.

## 4. ITP im MVP

Die Architektur folgt den individuellen, experimentellen Entwürfen [ITP Core -00](https://datatracker.ietf.org/doc/draft-martinez-itp-core/) und [ITP Lifecycle -00](https://datatracker.ietf.org/doc/draft-martinez-itp-lifecycle/). Beide sind veränderlich. Jede Prüfaussage beinhaltet die verwendete Entwurfs- und Regelversion. Ein Wechsel der Protokollversion braucht eigene Kompatibilitätstests.

### 4.1 Zwei Eingänge, ein lokaler Prüfprozess

**Normaler E-Mail-Anhang.** Das System legt eine lokale Prüfakte an und speichert den Hash der unveränderten Datei. Dieser Hash belegt den Zustand ab Empfang. Die Herkunft bleibt ohne eigenen Nachweis offen. Aus dem Anhang wird niemals ein rückwirkend vom Lieferanten signierter ITP-Umschlag erzeugt.

**Echter ITP-Umschlag.** Die Anwendung importiert einen vorhandenen Umschlag über einen lokalen Dateieingang oder einen Partneradapter. Für den Pilot können zwei kontrollierte Installationen solche Umschläge austauschen. Eine zusätzliche Übertragung als Mailanhang ist eine lokale Transportvereinbarung. Der reguläre ITP-Versand zwischen Netzwerkknoten hat eigene HTTP-Anforderungen. Bei parallel empfangener Datei und Umschlag muss der Hash der tatsächlich genutzten Originaldatei mit dem referenzierten Dokument übereinstimmen. Eine Kopie erzeugt keinen weiteren offenen Posten.

Der [Core-Entwurf §3.3](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#section-3.3) trennt einen lokalen Verifizierer von einem vollständigen Versand- oder Empfangsknoten. Für den ersten Pilot ist eine begrenzte Teilmenge vorgesehen. Erst die Umsetzung aller vorgeschriebenen Verifikationsschritte aus §11 rechtfertigt die Bezeichnung als vollständiger Verifizierer. Unbekannte oder nicht implementierte Nachweise führen zu einem sichtbaren offenen Befund. Ein fehlgeschlagener ITP-Nachweis darf nie zum normalen unsignierten Eingang umklassifiziert werden.

### 4.2 Entdecken und Akzeptieren

1. Ausgangspunkt ist eine bekannte Domain, ein akzeptiertes Teilnehmerdokument oder eine eindeutige PID aus dem eigenen Bestellstamm. Ohne bekannte Domain kann ein konfiguriertes Verzeichnis nach exakt dieser PID gefragt werden. Ein Verzeichnis verteilt signierte Dokumente und erhält kein Freigaberecht.
2. Optional `_itp.firma.example` als TXT mit etwa `v=ITP1; id=20261214a` abfragen. `id` beschreibt die Version der Metadaten. `pid` ist optional und zunächst eine Behauptung. `kt` bezeichnet zulässige JWK-Fingerabdrücke. Bei mehreren passenden ITP-Einträgen schlägt die Erkennung für diese Domain fehl.
3. Über `https://firma.example/.well-known/itp` die Metadaten und daraus den Verweis auf das signierte Teilnehmerdokument ermitteln. Die Webseite enthält weder Kundendaten noch Zahlungsdetails. Ein gültiges HTTPS-Zertifikat allein reicht zur Akzeptanz nicht aus.
4. Signatur des Teilnehmerdokuments mit einem dort enthaltenen, nicht delegierten Schlüssel prüfen. Nur lokal vorkonfigurierte Vertrauensanker akzeptieren. Herausgeber, zulässige Rollen, Attesttypen, Länder, Gültigkeit und Listenfolge prüfen. Ein von der Rechnung selbst mitgelieferter neuer Vertrauensanker wird verworfen.

[Core §6.2](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#section-6.2) kennt drei alternative Grundlagen für ein Teilnehmerdokument.

| Pfad | Erforderliche Nachweise | Konsequenz für den Pilot |
|---|---|---|
| 1 | Ein akzeptierter Herausgeber bindet PID und Schlüssel durch `kyb` oder `tax-registration` | Ein vorhandener Anbieter kann die Identifikation übernehmen. Die eigene VIES-Abfrage reicht nicht aus. |
| 2 | Validiertes DNSSEC, passender `kt` und akzeptiertes `domain-control` für genau diese Firma, Domain und diesen Schlüssel | Nutzt die DNS-Idee. Der DNS-Eintrag allein genügt nicht. |
| 3 | Signierender Schlüssel mit geeigneter X.509-Kette und eindeutiger PID-Zuordnung nach lokal akzeptiertem Zertifikatsprofil | Ein passendes Unternehmenssiegel kann den Einstieg erleichtern. Ein normales Webzertifikat genügt nicht. |

Pfade 1 und 3 sind ohne eigene Domain möglich. Daraus folgt keine pauschale Bestätigung der Maildomain. Pfad 2 darf die stärkeren Pfade nicht ablösen. Ein späteres Teilnehmerdokument darf bekannte Schlüssel nicht entfernen und keinen protokollierten Widerruf rückgängig machen. Versionsrückschritte ablehnen. Bei gleicher Sequenz und abweichendem Inhalt gelten die Transparenzregeln des Entwurfs. Im Zweifel die Aktualisierung anhalten.

Für den Testbetrieb werden getrennte, lokal akzeptierte Testanker verwendet. Produktionskonfigurationen dürfen sie nicht laden. Vor einem realen Betrieb muss nachgewiesen sein, wer die benötigten Atteste tatsächlich ausstellt, Statuslisten und Transparenzbelege betreibt und im Schadensfall widerrufen kann. Der Entwurf beschreibt die Referenzimplementierung als in Entwicklung. Ohne nutzbare Herausgeber bleibt der unsignierte lokale Prüfpfad verfügbar.

### 4.3 Prüfablauf des ITP-Adapters

| Schritt nach [Core §11](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#section-11) | Technischer Inhalt |
|---|---|
| 1 | Größenlimits, I-JSON, keine doppelten Schlüssel, korrekte JWS-Struktur und kritische Felder |
| 2 | Teilnehmerdokument und Identitäten des Ausstellers und Verkäufers prüfen. Im Pilot nur Direktrechnung an den erwarteten Käufer. Andere Rollen separat behandeln. |
| 3 | Signaturen über die empfangenen Bytes prüfen. Keine Neuserialisierung vor der Prüfung. `typ`, `crit`, `itp_role`, `kid`, `alg`, `sig_algs`, Schlüsselrolle und vertrauenswürdige Zeit auswerten. |
| 4 | Den SHA-256-Digest des Originaldokuments aus den exakten Bytes neu berechnen. Felder des signierten Kerns mit dem strukturierten Beleg abgleichen. Im Pilot nur eingebettetes `content_b64`, externe `href` bleiben offen. |
| 5 | Transparenzbelege und gegebenenfalls Inklusionsbeweise nachprüfen. Fehlende Registrierung allein ist kein Fälschungsnachweis. |
| 6 | Zusätzliche Nachweise und Dokumentfassungen prüfen. Fehlende Pflichtnachweise gesondert darstellen. |
| 7 | Umschlag und wirtschaftlichen Beleg auf Dubletten prüfen. Erneute Zustellung kann weitere Nachweise enthalten. |
| 8 | Signierte Statusfolge prüfen. Widersprüche, Korrekturen und Abtretungen im Pilot zurückstellen. |

Fehler in den ersten vier Schritten betreffen die Umschlaggültigkeit. Nicht beschaffbare Daten werden lokal als unvollständig markiert. Ergebnisse der Schritte 5–8 werden gesondert ausgewiesen und können den Zahlungsvorgang unabhängig von der Signatur stoppen. Die lokale Bezeichnung `VERIFIED` ist für vollständig geprüfte, im Pilot unterstützte Fälle reserviert. Andernfalls gilt `INCOMPLETE`, `RECENT`, `INVALID` oder `ABSENT`. Eine lediglich mathematisch korrekte Signatur erreicht diesen Status nicht.

Nach Core §6.4 muss eine vollständige Implementierung Ed25519, ES256 und PS256 prüfen können. Die lokale Pilotsequenz beginnt mit Ed25519 und verweigert positive Aussagen zu noch nicht unterstützten Fällen. Für den Protokolltest nie Produktionsschlüssel einsetzen.

### 4.4 Bankattest, Schlüsselalter und Änderungen

- Das private Kontoattest `payment-account` kommt gemäß [Lifecycle §§6–8](https://datatracker.ietf.org/doc/html/draft-martinez-itp-lifecycle-00#section-7) von der kontoführenden Institution oder einem Dienst, der diese befragt. Es ist höchstens 90 Tage gültig. `sub` muss den Zahlungsempfänger als PID-URN benennen. Vollständiges offengelegtes Konto, Herausgeber, Status, Signatur und Gültigkeit müssen passen. Das Attest gehört in den geschützten Austausch, niemals in das öffentliche Teilnehmerdokument.
- Eine gewöhnliche API-Antwort zum Kontonamen ist kein solches signiertes Attest. Sie liefert einen separaten Befund. Wenn `payment.methods` Konten attestiert und die Rechnung ein nicht abgedecktes Konto enthält, liegt ein Konflikt vor.
- Bei erstmalig über eine registrierte Attestierung gebundenem Schlüssel gelten 72 Stunden ab Registrierung. Bei der erstmaligen Annahme eines Schlüssels über Zertifikatspfad 3 zählt `notBefore` des Zertifikats. Neue Schlüssel bei einem Wechsel müssen durch die vorgesehene Kontinuität oder einen geeigneten Transparenzbeleg gedeckt sein. Nicht jeder reguläre Wechsel löst dieselbe Frist aus. Unbekannte Zeitpunkte liefern keinen positiven Befund.
- Solange ein relevanter Schlüssel `recently bound` ist, gelten Zahlungsdaten aus dieser Signatur als unbestätigt. Nach Fristablauf erneut prüfen. Die Frist läuft nicht pauschal ab Rechnungseingang. Eine abgelaufene Wartezeit ersetzt weder die Kontoprüfung noch eine menschliche Erstfreigabe.
- Einen vereinbarten ITP-Kanal und `pin_max_age` aus akzeptierten Teilnehmerdokumenten berücksichtigen. Bei fehlendem erwarteten Nachweis gilt im Pilot eine Sperre für den vorliegenden Eingang. Die lokale Vertragsregel kann über die technische Bindungsdauer hinaus gelten.
- Zahlungsdaten bei einem Erstkonto oder einer Abtretung benötigen eine eigene menschliche Entscheidung. Die im Pilot zusätzlich verlangte zweite Person und der Rückruf bei jeder Kontoänderung sind eigene Betriebsregeln.

### 4.5 Versand ohne zentrales Rechnungsportal

Der optionale Sender liest den finalen, im ERP freigegebenen Beleg aus einem geschützten Exportpfad. Er vergleicht Verkäufer, Empfänger, Betrag und Konto mit der freigegebenen Buchung und den erlaubten Konten der eigenen Firma. Abweichungen halten den Versand an.

Das ERP oder der angebundene Dienst bildet den ITP-Kern inklusive Originaldatei und Digest, verwendet eine neue UUIDv7 und signiert gemäß Core §7. Der private Schlüssel liegt außerhalb des Mailkontos in einem geeigneten Schlüsseldienst. Keine freie Signaturfunktion für beliebige Anhänge. Das Mailkonto darf weder Bankverbindungen verwalten noch Signaturschlüssel austauschen.

Die Buchhaltung empfängt den Nachweis zusammen mit dem Beleg oder über ihren bestehenden Partner. Bei einem regulären ITP-Transport übernimmt ein vollständiger Knoten die Zustellung. Ein kompromittiertes Mailkonto kann eine unsignierte Fälschung liefern oder Nachweise entfernen. Die gespeicherte Kanalerwartung verhindert eine unbemerkte Herabstufung. Wird dagegen der freigebende ERP-Prozess selbst kompromittiert, können gültige Signaturen entstehen. Deshalb bleibt die sachliche Kontrolle getrennt.

## 5. Architektur für den Eigenbetrieb

**Eine Installation pro Käufer.** Für den Pilot reichen Docker Compose, ein lokaler Anwendungsdienst, ein isolierter Parser, PostgreSQL, ein separater Worker und ein geschützter Dateispeicher. Vorhandenes Traefik kann HTTPS terminieren. Kein öffentlich erreichbarer Eingang für Zahlungsfreigaben.

| Komponente | Technische Entscheidung und Rechte |
|---|---|
| Eingang | Start mit geschütztem Importordner für EML, XML, PDF und ITP. Danach auf ein einzelnes Rechnungspostfach beschränkter Nur-Lese-Zugang. Keine Berechtigung zum Versand. |
| Parser | Eigener Container ohne Netzwerk und ohne Datenbankzugang. Größen- und Zeitlimits, keine DTDs oder externen Entitäten, keine aktiven PDF-Inhalte. Ausgaben sind nicht vertrauenswürdig. |
| Anwendung | Django mit DRF, Admin-Oberfläche oder einfache serverseitige Prüfansicht, Rollen für Einkauf, Buchhaltung, Freigabe und Administration. OIDC mit MFA. |
| Worker | Datenbankgestützte Aufträge mit eindeutigen Verarbeitungsschlüsseln und begrenzten Wiederholungen. DNS, HTTPS, Register und Bank nur über freigegebene Adapter. Netzwerkzugriff auf öffentliche, zulässige Ziele begrenzen. Auch Weiterleitungen und aufgelöste Adressen prüfen. |
| Datenhaltung | PostgreSQL, verschlüsselte Originale mit restriktiven Leserechten, getrennte Schlüssel je Installation, verschlüsselte Backups mit Rücksicherungstest. |
| Prüfprotokoll | Versionierte Entscheidungen mit Quellenbezug und Akteur. Regelmäßig signierte Prüfpunkte in einen getrennt verwalteten, schreibgeschützten Speicher exportieren. Ein lokaler Hash allein schützt nicht vor einem Administrator mit Vollzugriff. |
| ERP-Schnittstelle | Anfangs lesender CSV-Import von Lieferanten, Bestellungen, Kontofreigaben und Zahlungsjournal. Später Prüfung des endgültigen Zahlungsentwurfs über lokalen API-Aufruf. Kein Bankzugang für die Anwendung erforderlich. |

Externe Abfragen nur nach Zweck und Bedarf. Die Bank kann Namen und IBAN sehen, DNS-Resolver und beteiligte Webserver können Domainabrufe beobachten. Deshalb Metadaten zwischenspeichern, keine Belegdaten in URLs, keine vollständigen IBANs in technischen Logs. Ein lokales Deployment macht externe Abfragen nicht unsichtbar.

### Eingangsformate

- XRechnung in UBL und CII mit dem [KoSIT-Validator](https://github.com/itplr-kosit/validator) und einer zur Rechnung passenden [XRechnung-Konfiguration](https://github.com/itplr-kosit/validator-configuration-xrechnung) prüfen.
- ZUGFeRD mit unterstütztem EN-16931-Profil verarbeiten. XML extrahieren, den strukturierten Inhalt für die Freigabe selbst darstellen und die sichtbaren Zahlungsdaten vergleichen. Widerspruch sperrt, unklarer Vergleich führt zur Sichtprüfung. Eine formal gültige Rechnung kann betrügerisch sein.
- Reines PDF im Pilot als manuell zu prüfende Quelle behandeln. Datenextraktion darf Felder vorschlagen. Unsichere Erkennung, Bild-PDF oder mehrere mögliche Zielkonten bleiben offen.
- Mindestens [Rechnungsnummer, Bestellbezug, Verkäufer, Käufer, Zahlungsempfänger, IBAN, Währung und Zahlbetrag](https://docs.peppol.eu/poacc/billing/3.0/rules/ubl-tc434/) berücksichtigen. Bei EN 16931 insbesondere BT-1, BT-13, BT-27, BT-31, BT-44, BT-48, BT-59, BT-84, BT-5 und BT-115. Geldbeträge als Dezimalzahl oder ganzzahlige Untereinheiten speichern. Für die Überweisung den fälligen Betrag verwenden. Anzahlungen können ihn vom Bruttobetrag unterscheiden.

### Minimales Datenmodell

| Tabelle | Wesentliche Felder |
|---|---|
| `supplier` | `id, legal_name, register_ref, state, revision` |
| `identity_binding` | `supplier_id, kind, normalized_value, authority, evidence_id, valid_from, valid_until, revoked_at` für PID, Domain, Kanal, Schlüssel |
| `account_binding` | `supplier_id, payee_id, iban_ciphertext, iban_tag, scope, state, first_paid_at, revision, evidence_id` |
| `evidence` | `id, kind, source_group, source_ref, subject, scope_digest, verified_at, expires_at, actor_id, status` |
| `invoice` | `id, supplier_id, buyer_id, order_id, number, doc_type, issue_date, amount_due, currency, original_sha256, envelope_digest, storage_ref` |
| `check_run` | `invoice_id, rule_version, draft_version, evidence_refs, bank_result, route, reason_codes, created_at` |
| `approval` | `scope_digest, reviewer_id, role, decision, created_at, expires_at` |
| `payment_event` | `payment_ref, invoice_id, status, scope_digest, bank_ref, observed_at` |

Ein interner Kontovergleich kann `HMAC-SHA-256` über die normierte IBAN mit einem privaten, installationsspezifischen Vergleichsschlüssel verwenden. Für die Anzeige und den Bankabgleich bleibt eine separat verschlüsselte Fassung erforderlich. Das HMAC ist ein lokaler Suchindex und wird nie veröffentlicht.

Zustände der Kontoverbindung sind `PROPOSED`, `APPROVED`, `PAID_CONFIRMED` und `REVOKED`. Eine häufig wiederholte IBAN und eine einmal ausgeführte Überweisung begründen für sich kein Vertrauen. Erst dokumentierte Freigabe plus abgeglichener Zahlungsausgang ergeben ein Bestandskonto. Ein einmaliges Mandat ist nach Verbrauch nicht wiederverwendbar.

### Lokale API und Transaktionsgrenzen

| Aufruf | Verhalten |
|---|---|
| `POST /v1/imports` | Datei und interner Quellbezug, idempotenter Import, Rückgabe von `case_id` |
| `GET /v1/cases/{id}` | Erwartete und beobachtete Werte nebeneinander, Herkunft, Unsicherheiten und nächste Aufgabe |
| `POST /v1/cases/{id}/callbacks` | Bestätigungsdaten mit Kontaktquelle und Rollenbezug serverseitig vergleichen |
| `POST /v1/cases/{id}/check-payment` | Zahlungsentwurf mit Empfänger, IBAN, Betrag, Währung, Referenz und Buchungs-ID prüfen, aktuellen Bankbefund zuordnen |
| `POST /v1/cases/{id}/reviews` | Entscheidung einer authentifizierten Person über die aktuelle Version. Zweite Person muss verschieden sein. |
| `POST /v1/cases/{id}/reconcile` | Berechtigten Import des Zahlungsjournals abgleichen, Bestandsstatus und Dublettenindex aktualisieren |

Keine vom Client gesetzten Felder wie `verified=true`, `bank=MATCH` oder `callback=true` akzeptieren. Nur vertrauenswürdige interne Adapter erzeugen diese Befunde aus belegten Quellen. Ein manueller Bankvermerk läuft über getrennte, berechtigte Eingabe und Kontrolle.

Der Server bindet eine Entscheidung über einen kanonisch erzeugten `scope_digest` an Käufer, Lieferant, Zahlungsempfänger, Beleg- und Umschlagdigest, Bestellung, Konto-Tag, Betrag, Währung, Verwendungszweck, Fälligkeit, Zahlungs-ID, Stammdatenrevision und Regelversion. Selbst bei unveränderter Summe macht eine neue Ziel-IBAN den alten Beschluss unbrauchbar.

Vor dem Export unter Transaktionssperre Gültigkeit und Status der Nachweise, Zweitfreigabe, Versionen und Dubletten erneut kontrollieren. Für den eingeschränkten Pilotfall genau eine aktive Zahlungsreservierung pro Forderung zulassen. Wiederholte Importe nicht als neue Verbindlichkeit anlegen. Ein Versand desselben Belegs über unterschiedliche Kanäle wird zusammengeführt. Bei gleicher wirtschaftlicher Referenz und geändertem Inhalt ist die Korrektur separat zu klären. Zahlungsdatei und freigegebenen Export anhand des Digests oder über eine authentifizierte Schnittstelle vergleichen. Bleibt die Datei nach dem Export veränderbar, muss die Endkontrolle im Bankkanal erfolgen.

**Betriebsgrenze.** Beim reinen Postfachbetrieb ist eine Sperre eine interne Warnung. Erst ein verpflichtender Prüfpunkt im ERP oder im Freigabeprozess kann das Weiterreichen eines abgewiesenen Zahlungsauftrags technisch verhindern. Bereits autorisierte Zahlungen kann dieser Dienst nicht stoppen.

## 6. Entscheidungsregeln

Die Regeln wirken in der gezeigten Reihenfolge. Sämtliche Befunde bleiben sichtbar. Ein positiver Kontonamenstreffer überstimmt keinen Widerspruch.

| Priorität | Ergebnis | Beispiel |
|---|---|---|
| 1 | `SPERRE` | Falscher Käufer, ungültige Signatur, PDF/XML-Konflikt, Dublette, abweichender Zahlungsempfänger, fehlender vereinbarter ITP-Nachweis, widerrufenes Konto oder `NO_MATCH` |
| 2 | `KLAERUNG` | Fehlender Beleg zur Identität, Status nicht erreichbar, ungeprüfte Erst-IBAN, neue IBAN ohne Rückruf, `CLOSE`, `PENDING` oder unbekannte Leistung |
| 3 | `VIER_AUGEN` | Bestätigtes Erstkonto oder bestätigter Kontowechsel, vollständige übrige Nachweise |
| 4 | `REGELPROZESS` | Bereits ausdrücklich freigegebenes und verwendetes Konto, Prüfdaten aktuell und ohne Konflikt |

Ein neuer Zugang ohne eindeutige Vorgeschichte wird niemals automatisch als Erstkontakt klassifiziert, wenn es auch ein Kontowechsel bei einer bestehenden Gesellschaft sein könnte. Im Zweifel bleibt der Verlauf unbekannt. Die Sperre bezieht sich auf den konkreten Vorgang. Eine fremde Mail darf weder ein bestehendes Konto sperren noch die gespeicherte Identität umschreiben.

### Beispiel einer Prüfantwort

```json
{
  "case_id": "DEMO-41",
  "invoice_origin": "UNSIGNED",
  "supplier": "CONFIRMED_FROM_ORDER",
  "channel": "CONFIRMED_FROM_CONTRACT",
  "account": "FIRST",
  "bank": "MATCH",
  "bank_source": "BANK_PORTAL_MANUAL",
  "route": "KLAERUNG",
  "reason_codes": ["FIRST_ACCOUNT_UNCONFIRMED"],
  "next_action": "CALL_KNOWN_CONTACT"
}
```

Nach erfolgreichem Rückruf wechselt der Vorgang zur Vier-Augen-Prüfung. Das Feld `invoice_origin` bleibt unverändert. Damit kann die Buchhaltung später erkennen, warum sie eine unsignierte Rechnung akzeptiert hat.

## 7. Dezentraler Betrieb und offene Entwicklung

Der öffentlich verfügbare Teil sollte Parseradapter, Prüfregeln, ITP-Verifizierung, Schnittstellen und synthetische Testfälle umfassen. Für eine möglichst einfache Einbettung in kommerzielle ERP-Systeme wäre [Apache-2.0](https://opensource.org/license/apache-2.0) eine mögliche Lizenz. Die Lizenzwahl vor Veröffentlichung und die Rechte an Abhängigkeiten gesondert klären. Mit diesem Entwurf wird noch keine Veröffentlichung oder Lizenzierung vorgenommen.

| Lokal beim Käufer | Optional bei unabhängigen Diensten | Bleibt außerhalb öffentlicher Verzeichnisse |
|---|---|---|
| Stammdaten, Bestellungen, Kontohistorie, Regeln, Freigaben und Belege | Signierte Teilnehmerdokumente, Vertrauenslisten, Statusdienste, Bankabgleich, gegebenenfalls Transparenzdienste | Rechnungsinhalte, konkrete Geschäftsbeziehungen, IBAN-Listen und Rechnungsnummern |

Mehrere Betreiber dürfen dieselben signierten Metadaten ausliefern. Ein Betreiberwechsel darf keinen Wechsel der akzeptierten Firmenidentität bewirken. Ein kompromittiertes Verzeichnis kann Antworten unterdrücken oder alte Daten liefern. Verfallszeiten, gespeicherte Sequenzen, gesonderte Widerrufsprüfung und mehrere unabhängige Bezugswege begrenzen dieses Risiko.

**Vertrauen bleibt erforderlich.** Die kontoführende Bank, akzeptierte Attestierungsstellen, die eigene Einkaufsfreigabe sowie die Verteilung von Softwareupdates bleiben sensible Punkte. Vertrauensanker getrennt vom Programm aktualisieren. Änderungen an Ankern und Regeln von zwei Personen bestätigen lassen. Versionsgebundene Images, signierte Releases, reproduzierbare Builds und eine Komponentenliste vorsehen. Keine globale Standardliste, die ein einzelner Hersteller nach Belieben ändern kann.

## 8. Umsetzung und Abnahme

| Etappe | Ergebnis | Abnahmekriterium |
|---|---|---|
| A · Lokaler Eingang | Importordner, XRechnung, ZUGFeRD, PDF-Sichtung, ERP-CSV und Prüfakte | Derselbe Beleg aus zwei Kanälen erzeugt nur einen offenen Vorgang. |
| B · Erstkontakt | Rückrufmaske, Vertragsevidenz, Bankportalbefund, Vier-Augen-Prüfung | Ein neuer Kontoinhaber aus der Mail kann den erwarteten Zahlungsempfänger nicht überschreiben. |
| C · ITP-Labor | Zwei unabhängige Installationen, getrennte Testschlüssel, Test-Herausgeber, signierte Umschläge, Status-, Widerrufs- und Zeitprüfung | Nur vertrauenswürdig gebundene Testidentitäten bestehen. Testanker funktionieren nie in Produktion. |
| D · Zahlungsabgleich | Letzte Prüfung gegen ERP-Entwurf und Zahlungsausgang, Parallelitäts- und Wiederanlauftests | Jede Änderung nach Prüfung entwertet den Beschluss. Zwei parallele Exporte reservieren dieselbe Forderung höchstens einmal. |
| E · Pilot | Zunächst im Beobachtungsmodus mit realen internen Prozessen | Buchhaltung und IT haben ungeklärte Fälle, Fehlalarme und Umgehungsmöglichkeiten bewertet. |

**Messwerte für die Pilotentscheidung.** Anteil der ersten Rechnungen mit bereits bekannter Kontoverbindung, notwendige Rückrufe pro 100 Erstkontakte, Zeit je Klärung, Anteil nicht verfügbarer Bankabgleiche, unnötig angehaltene Folgerechnungen und Änderungen nach der Freigabe. Die Werte nach Bestandslieferanten, Erstkontakten und Kontowechseln trennen. Keine Erkennungsquote aus synthetischen Testfällen ableiten.

### Stand des beiliegenden Referenzmodells

`oic/policy.py` ist eine eigenständige Python-Funktion für den Entscheidungsweg. `tests/test_policy.py` prüft 31 Fälle. Die Funktion verarbeitet bereits festgestellte interne Befunde und entscheidet ausschließlich über die nächste Aufgabe. Sie enthält keine Benutzerverwaltung, Parser, Persistenz, Prüfung von Signaturketten oder Zahlungsanbindung.

```bash
python3 -B -m oic.policy
python3 -B -m unittest -v
```

Die Beispiele laufen ab Python 3.10 ohne externe Pakete. Für eine reale Anwendung sind die Nachweisadapter, Zugriffsrechte, Versionen, Transaktionsgrenzen und die technische Durchsetzung im ERP separat zu implementieren und zu prüfen.

**Separater Protokolltest.** Für beide [Testvektoren aus ITP Core, Anhang C](https://www.ietf.org/archive/id/draft-martinez-itp-core-00.html#appendix-C) wurden Dokumentdigest, Umschlagdigest, Schlüsselfingerabdruck, Ed25519-Signatur und das HMAC für den Transparenznachweis lokal nachgerechnet. Eine nachträgliche Änderung der signierten Bytes wurde in beiden Fällen abgewiesen. Das bestätigt die Reproduzierbarkeit dieser Werte. Tests mit einer produktiven Bank, einer realen Attestierungsstelle oder zwei unabhängigen ITP-Implementierungen stehen aus.
