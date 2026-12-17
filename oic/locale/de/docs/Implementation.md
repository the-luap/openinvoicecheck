# OpenInvoCheck (OIC) · Implementierungsplan

**Planungsstand 17. Dezember 2026 · Ziel ist ein beobachtender Pilot bei einem Käufer.** Die Buchhaltung soll bei einer Rechnung sofort erkennen, welche Angabe abweicht, worauf sich der Vergleich stützt und wer als Nächstes was prüfen muss. Zahlungen bleiben im bestehenden ERP- und Bankprozess.

[Bedienkonzept](planning/UX.md) · [Klickbarer UI-Entwurf](../../../../docs/planning/review-case.html) · [Externe Schritte und Anleitungen](planning/External-checks.md) · [Fachkonzept](ITP-design.md) · [Technikreview, S. 5](review/Technical-review.pdf#page=5)

## 1. Was zuerst gebaut wird

**Erstes vorführbares Ergebnis** ist eine einzige vollständige Prüfakte. Eine Testrechnung trifft ein, die erste IBAN ist unbekannt, die Bank meldet einen Treffer. OIC erklärt, weshalb der Kontonachweis fehlt. Eine Mitarbeiterin erfasst einen unabhängigen Rückruf. Ein Kollege sieht denselben Entwurf zur Zweitprüfung. Ändert sich die IBAN, muss er sofort sehen, welche Nachweise ihre Gültigkeit verloren haben.

Der [Python-Regelkern](../../../../oic/policy.py) kann die nächste Aufgabe bereits bestimmen. Er bekommt heute lediglich Werte wie `callback=True`. Er kann deshalb nicht erkennen, **für welches Konto** angerufen wurde. Der erste Entwicklungsschritt schließt genau diese Lücke aus dem [Reviewbeispiel A/B](../../../../checks/review_cases.py). Die Anwendung übernimmt die Zuordnung vor jedem Aufruf von `evaluate()`.

| Umfang | Entscheidung |
|---|---|
| Pilot | Deutsche B2B-Einkäufe, EUR, SEPA, ein Käufer je Installation, eine Forderung mit einem direkten Zahlungsempfänger. Eingang aus Ordner oder Upload, lesende ERP-Exporte, Rückruf, Bankportal, Zweitprüfung, Journalabgleich. |
| Außerhalb des Pilotumfangs | Abtretung, mehrere Zahlungsempfänger, Teilzahlungen und unklare Gutschriften sichtbar aussteuern. Fremder Empfänger bleibt bei Widerspruch gesperrt. Kein positiver Standardpfad für unbekannte Sonderfälle. |
| Spätere Ausbaustufen | Postfach, Bank-API, verbindliche ERP-Prüfung und ITP-Labor jeweils separat aktivieren und abnehmen. Der erste Käufer benötigt weder eigene DNS-Einträge noch einen ITP-Anbieter. Lieferanten brauchen keinen OIC-Zugang. |
| Grenze | OIC löst niemals eine Zahlung aus. Im Beobachtungsmodus bedeutet „Sperre“ eine interne Warnung. Auf jeder Akte steht, ob das ERP diese technisch durchsetzt. |

## 2. Bauweise und Betrieb

Eine gemeinsame Python-Anwendung mit getrennten Fachmodulen hält Entwicklung und Updates überschaubar. **Ein Release, eine Konfiguration, ein Compose-Projekt pro Käufer.** Die folgenden Festlegungen sind Vorschläge für den ersten Betrieb. Bestehende Regeln, Tests und Markenmittel werden weiterverwendet.

| Baustein | Umsetzung und klare Grenze |
|---|---|
| Web und API | Python 3.13, Django 5.2 LTS in gepflegtem Patchstand, serverseitige Templates und wenige lokale JavaScript-Module. Gemeinsame Formulare und Komponenten. API mit Django REST Framework erst für benötigte Integrationen. Die Arbeitsoberfläche ist rollenspezifisch. Django-Admin bleibt der technischen Verwaltung vorbehalten. |
| Fachkern | `oic/policy.py` bleibt unabhängig von Django. Neue Module für Akten, Nachweise, Entscheidungen und Adapter. UI, API und Hintergrundaufträge benutzen dieselben Anwendungsfunktionen mit Rechteprüfung, Versionierung und Protokollierung. |
| Daten und Aufträge | PostgreSQL, ein Anwendungsschema, Migrationen im Release. Web und Worker verwenden dasselbe Image. Datenbankgestützte Aufträge mit eindeutiger ID, begrenzten Wiederholungen und sichtbarer Fehlerliste. Für den Pilot entfallen Redis, Kubernetes und ein eigener Suchdienst. |
| Dateien und Parser | Original unverändert verschlüsselt ablegen. Worker übergibt eine isolierte Arbeitskopie über begrenzte Übergabeverzeichnisse. Parser ohne Netzwerk, Datenbank, Schlüssel oder Docker-Zugang, als unprivilegierter Nutzer mit Ressourcenlimits. Keine aktiven PDF-Inhalte, DTDs oder externen Entitäten. Ausgabe erneut gegen Schema prüfen. |
| Zugänge | Nur der interne HTTPS-Einstieg ist erreichbar. Vorhandener Reverse Proxy oder mitgeliefertes Proxy-Profil. Anmeldung über OpenID Connect mit MFA beim Identitätsanbieter. Rechte pro Organisation, Vorgang und Aktion serverseitig kontrollieren. Technische Administration erhält keine automatische Fachfreigabe. |
| Beobachtbarkeit | Betriebsansicht mit Dienstzustand, ältestem Auftrag, abgewiesenen Importen, letztem erfolgreichen Abgleich und letztem Rücksicherungstest. Diagnose über Vorgangs-ID. Keine vollständigen IBANs, Belege, Zugangsdaten oder Rückrufinhalte in technischen Logs. |

Die Basis bilden die [Django-Kompatibilitätsangaben](https://docs.djangoproject.com/en/5.2/faq/install/), [Docker Compose für einen Server](https://docs.docker.com/compose/how-tos/production/) und [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html). Paketstände, Container-Digests und unterstützte Kombinationen werden pro Release festgehalten. Ein Browser am Arbeitsplatz genügt.

### Datenfluss und fachliche Invarianten

1. **Eingang sichern.** Original, Empfangsweg, Uhrzeit und SHA-256 speichern. Identische Eingänge als weitere Quellen verknüpfen. Käufer, Lieferant, Belegart und Rechnungsnummer bilden einen zweiten fachlichen Vergleich. Bei gleichem Geschäftsvorfall mit anderem Inhalt eine Korrekturprüfung eröffnen.
2. **Soll und Ist trennen.** Bestellung und Lieferantenstamm liefern die Erwartungen. Rechnung und Zahlungsentwurf liefern beobachtete Werte. Bei jeder Aussage Herkunft, Ursprungsgruppe, Zeitpunkt und Gültigkeit festhalten. Zwei Anhänge derselben E-Mail zählen als eine Quelle. Geldbeträge dezimal mit Währung speichern und den fälligen Betrag verwenden.
3. **Entwurf versionieren.** Das [Datenmodell aus Abschnitt 5](ITP-design.md) um unveränderliche Entwurfsversionen und externe Aufgaben ergänzen. Serverseitig einen kanonischen `scope_digest` aus Käufer, Lieferant, Empfänger, Auftrag, Beleg- und Umschlaghash, Konto-Tag, Betrag, Währung, Referenz, Fälligkeit, Zahlungs-ID, Stammdatenrevision und Regelversion bilden. Vollständige IBAN verschlüsselt speichern, Vergleichsindex installationsspezifisch schützen.
4. **Befunde ableiten.** Nur passende, gültige und nicht widerrufene Nachweise berücksichtigen. Identitätsnachweise dürfen im belegten Geltungsbereich wiederverwendet werden. Rückruf, konkreter Bankbefund und Zweitprüfung gelten nur für den passenden Entwurf. Bei Änderungen alte Entscheidungen historisch erhalten, aktuelle Wirkung entziehen und neu prüfen. Auch Ablauf, Widerruf und Regelwechsel lösen eine Neubewertung aus.
5. **Entscheidung erklären.** Prüfstand, Regelversion, verwendete Nachweise und alle Gründe speichern. Vorrang gemäß Regelkern ist Sperre → Klärung → Vier-Augen-Prüfung → Regelprozess. Ein bestätigter Widerspruch bleibt sichtbar, auch wenn weitere Nachweise fehlen. Fachliche Route, Bearbeitungsstand und ERP-Zahlungsstatus sind getrennte Felder.
6. **Parallelität kontrollieren.** Schreibzugriffe verlangen die gelesene Version. Bei Konflikt neue Akte und Unterschiede zeigen, keine alte Bestätigung übernehmen. Zweitprüfung nur mit anderer natürlicher Person und eigener Sitzung. Bei der späteren ERP-Übergabe unter Transaktionssperre erneut validieren und pro Forderung höchstens eine aktive Reservierung zulassen. Nach Timeout erst den Status mit derselben Übergabe-ID abfragen.

**Schnittstellen.** Die [sechs vorgesehenen API-Aufrufe](ITP-design.md) schrittweise unter `/v1` einführen. Zuerst Import und Aktenansicht, dann Rückruf, Entwurfsprüfung, Review und Journalabgleich. Schreibende Aufrufe mit Wiederholungsschutz, Versionskonflikt als HTTP 409, maschinenlesbare Fehler mit Hilfe-ID. Der Client übermittelt Beobachtungen. Felder wie `verified=true` oder `callback=true` werden abgewiesen. Pro Schnittstelle [OpenAPI-Vertrag](https://spec.openapis.org/oas/), synthetisches Beispiel und Negativtest ausliefern.

## 3. Umsetzungsfolge mit Abnahme

Planungsannahme für die Orientierung sind zwei Vollzeitentwickler mit regelmäßiger Unterstützung aus Buchhaltung, UX und Betrieb. Die Größen sind **Kalenderwochen pro Abschnitt bei diesem Team**, keine Lieferzusage. Nach P1 mit realer Geschwindigkeit neu schätzen. Zugang zu ERP-Testexporten, Identitätsanbieter und Pilotbetrieb in P0 klären.

| Paket | Arbeit und Verantwortung | Fertig, wenn … | Richtwert |
|---|---|---|---|
| P0 · Referenzfall | Fachteam und Entwicklung definieren anonymes ERP-Beispiel, Rollen, Konto A/B und Ausfallfälle. CI führt die vorhandenen Tests aus. UX prüft den [Entwurf](../../../../docs/planning/review-case.html) mit der Buchhaltung. | Zehn Reviewfälle haben erwartete Texte und nächste Schritte. Der fehlerhafte A/B-Übergang ist reproduziert. | 1 Woche |
| P1 · Durchgängige Testakte | Entwicklung baut Compose-Grundsystem, Datenmodell, Nachweisbindung, Rollen, erste Liste und Akte. Synthetische Daten und lokaler Hilfeartikel zum Rückruf. | Erstkonto → Rückruf → Zweitprüfung funktioniert. Ein Wechsel zu B entwertet den Rückruf für A. Dieselbe Person kann nicht zweimal bestätigen. Neuinstallation auf leerem Testhost gelingt. | 2–3 Wochen |
| P2 · Echter Eingang | Importordner, Upload, ERP-CSV-Vorschau, geschützter Parser, XRechnung zuerst, danach ZUGFeRD, PDF und EML. Einkauf prüft Abweichungen. | Doppelte Einlieferung erzeugt eine Akte. Konflikt PDF/XML sperrt. Beschädigte Datei bleibt isoliert. Falsche ERP-Zuordnung lässt sich vor Übernahme korrigieren. | 2–3 Wochen |
| P3 · Fachlicher Abschluss | Einkauf und Buchhaltung erhalten Aufgaben, Rückruf ohne Vorbelegung, manuelle Bankkontrolle, Zweitprüfung, Wiedervorlage und lesenden Journalabgleich. Alle aktiven externen Schritte haben eine Anleitung und einen Negativtest. | Die zehn Reviewfälle bestehen als Anwendungstests mit definierten Testadaptern. Bankausfall bleibt offen, negativer Bankbefund sperrt. Erst bestätigter Zahlungsausgang plus Kontofreigabe ergibt ein Bestandskonto. | 2–3 Wochen |
| P4 · Betriebsfreigabe | IT prüft HTTPS, OIDC/MFA, Rechte, Sicherung, Wiederherstellung, Aktualisierung und Rückkehr zur Vorversion. UX prüft Barrierefreiheit und Aufgabenverständnis. | Eine zweite Person installiert und aktualisiert nach Anleitung ohne Entwicklerhilfe. Alle kritischen Tests bestehen, Audit-Export und Rücksicherung sind nachgewiesen. | 1–2 Wochen |
| P5 · Beobachtung | Ein Einkaufsteam und eine Buchhaltung vergleichen OIC mit dem bisherigen Prozess. Abweichungen wöchentlich klassifizieren. | Verantwortliche entscheiden anhand vorher vereinbarter Grenzwerte über Nacharbeit, Fortsetzung oder Abbruch. Jede übersehene kritische Abweichung ist aufgeklärt. | 2–4 Wochen Beobachtung |

**Damit ergeben sich zunächst 8–12 Wochen bis zum Pilotstart.** Externe Beschaffung, ungewöhnliche ERP-Formate und fehlende Testzugänge können den Termin verschieben. Ein manueller Pfad ist nur zulässig, wenn seine Aussagekraft ausreicht und er dokumentiert und geprüft ist.

### Danach getrennt entscheiden

- **Verbindlicher ERP-Prüfpunkt.** Erst nach P5 und Tests mit dem konkreten ERP. Jeder Exportweg muss dieselbe Prüfung durchlaufen. Änderungen, parallele Exporte, verlorene Antworten und Wiederanlauf testen. Bei Ausfall keine positive Bestätigung. Solange eine Datei nachträglich veränderbar ist, bleibt der letzte Abgleich im Bankkanal erforderlich.
- **ITP-Labor.** Zwei getrennte Installationen mit Testankern. Teilnehmerbindung, Status, Widerruf, Schlüsselalter, Kontoattest und negative Tests gemäß [Fachkonzept §4](ITP-design.md). Die beiden Signaturvektoren allein reichen nicht für `VERIFIED`. Unbekannter Nachweis bleibt offen, ungültiger oder verpflichtend fehlender Nachweis sperrt. Testanker in Produktivprofilen ablehnen.
- **Postfach und Bankdienst.** Nur bei belegtem Nutzen und passenden Berechtigungen aktivieren. Vor Freischaltung im Testsystem Fehler, Berechtigungsentzug und Rückkehr zum manuellen Prozess üben. Keine automatische Bankabfrage für eingehende E-Mails.

## 4. Standards mit überprüfbarem Nachweis

| Gebiet | Vorgabe für OIC | Abnahme im Release |
|---|---|---|
| Elektronische Rechnung | [EN-16931-Prüfartefakte](https://ec.europa.eu/digital-building-blocks/sites/spaces/DIGITAL/pages/467108974/Registry%2Bof%2Bsupporting%2Bartefacts%2Bto%2Bimplement%2BEN16931), [KoSIT-Bundles](https://xeinkauf.de/xrechnung/versionen-und-bundles/) für XRechnung 3.0.2 UBL/CII. [ZUGFeRD 2.5.2](https://www.ferd-net.de/publikationen-produkte/publikationen/detailseite/zugferd-252-deutsch) im Profil EN 16931 als Start. [2.6](https://www.ferd-net.de/publikationen-produkte/publikationen/detailseite/zugferd-26-deutsch) gilt ab 4. Januar 2027 und ist deshalb bereits für P2 einzuplanen. | Je Version und Profil gültige und fehlerhafte Referenzdateien, falsches Profil, BT-115 abweichend vom Brutto, abweichende IBAN. Validator, Regelpaket, Gültigkeit und Ergebnis protokollieren. Formatprüfung und Vertrauensentscheidung getrennt zeigen. |
| Bank und ITP | [Bundesbank zur Empfängerüberprüfung](https://www.bundesbank.de/de/aufgaben/unbarer-zahlungsverkehr/veroeffentlichungen/fragen-und-antworten-zu-echtzeitueberweisungen-und-empfaengerueberpruefung). [ITP Core -00](https://datatracker.ietf.org/doc/draft-martinez-itp-core/00/) und [Lifecycle -00](https://datatracker.ietf.org/doc/html/draft-martinez-itp-lifecycle-00) als experimentelle Entwürfe. | Alle fünf internen Bankzustände testen. Herkunft manuell/API sichtbar. Verwendete ITP-Version fixieren. ITP-Import ohne passenden Adapter in Klärung geben und keinen stillen Wechsel auf unsigniert erlauben. |
| Anwendungssicherheit | [OWASP ASVS 5.0](https://asvs.owasp.org/downloads/) als Prüfkatalog mit Zielniveau 2. Rollen, Sitzungen, Eingaben, Dateiverarbeitung, Schlüsselverwaltung, Updates und Protokolle abdecken. | Anforderungs-ID, Test, Ergebnis, begründete Ausnahmen und Verantwortliche dokumentieren. Kritische offene Befunde verhindern den Pilotstart. |
| Bedienbarkeit | [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/) als Produktziel, [WAI-ARIA-Muster](https://www.w3.org/WAI/ARIA/apg/patterns/) für komplexe Komponenten. | Automatische und manuelle Prüfungen je Kernablauf nach [Bedienkonzept](planning/UX.md). |
| Betrieb und Daten | Je Käufer Datenzweck, Zugriff, Aufbewahrung, Löschung und Export mit Fachteam und Datenschutz festlegen. Signierte Releases, Komponentenliste, unveränderbare externe Prüfpunkte und verschlüsselte Backups. | Kein produktiver Import ohne freigegebene Konfiguration. Rücksicherung mit getrennter Schlüsselverwahrung und Auditvergleich auf isoliertem Ziel nachweisen. |

## 5. Ausrollen, aktualisieren und zurückkehren

**Zwei Profile mit demselben Release.** „Demo“ startet nur lokal mit fiktiven Fällen und Testidentitäten. „Pilot“ benötigt Käuferkonfiguration, TLS, produktive Identitäten und eigene Schlüssel. Testdaten und Testanker werden beim Wechsel nicht übernommen. Die Installationsanleitung liegt auch offline außerhalb der App im Releasepaket.

1. **Vorbereiten.** Versioniertes Paket mit Images, Compose-Datei, Beispielkonfiguration, Prüfsummen, Signatur, Migrationshinweisen und lokalem Startassistenten bereitstellen. Ziel ist eine einzige geführte Installation ohne lokalen Quellcodebau. Externe Voraussetzungen mit [B01 bis B06](planning/External-checks.md) prüfen.
2. **Einrichten.** Assistent fragt Betriebsprofil, interne URL, Datenpfade, Identitätsanbieter und ERP-Zuordnung ab. Geheimnisse über geschützte Dateien oder vorhandene Geheimnisverwaltung beziehen. Nur freigegebene Dienste erhalten Zugriff. Jeder Schritt zeigt Sollwert, Ergebnis, Korrektur und „Erneut prüfen“. Konfiguration vor Übernahme zusammenfassen.
3. **Testen.** Dienste starten, Migration einmalig ausführen, Bereitschaft von Web, Datenbank, Worker und Parser prüfen. Synthetische Rechnung bis zur getrennten Zweitprüfung durchspielen. App zeigt aktive Integrationen, Einschränkungen und letzte Prüfung. Ziel für einen vorbereiteten Host sind 15 Minuten bis zur Demo und 60 Minuten bis zum ersten Testfall im Pilotprofil, jeweils ohne externe Wartezeiten.
4. **Aktualisieren.** Vorab Versionssprung, Speicher und Sicherungsstand prüfen. Eingang anhalten, Aufträge kontrolliert auslaufen lassen, Datenbank und Dateien konsistent sichern. Neues signiertes Paket einspielen, Migration ausführen, Testfall und Journalvergleich wiederholen. Erst danach Eingang fortsetzen.
5. **Bei Fehlern.** Keine weiteren Importe oder Übergaben. Bei kompatiblem Schema vorherige Images und Konfiguration starten. Sonst konsistenten Stand isoliert wiederherstellen, Journal seit Sicherung abgleichen, Wiederholungen ausschließen. Freigabe durch Betrieb und Buchhaltung vor Wiederanlauf. Bereits ausgeführte Zahlungen bleiben im Bankjournal maßgeblich.

## 6. Erste Aufgaben und Freigabe

| Reihenfolge | Direkt umsetzbare Aufgabe | Nachweis |
|---|---|---|
| 01 | Aus [review_cases.py](../../../../checks/review_cases.py) einen automatisierten Regressionstest für A → B machen. | Der Test scheitert, wenn ein Rückruf für A bei B zählt. |
| 02 | Entwurfsversion und Nachweiszuordnung als reines Python-Modul entwickeln. | Betrag, Konto, Empfänger, Revision oder Ablauf einzeln ändern. Jede veraltete Bestätigung verliert ihre Wirkung. |
| 03 | Datenbankschema, Beispieldaten, Rollen und Compose-Demo hinzufügen. | Leerer Host, Neustart und wiederholter Import liefern denselben fachlichen Stand. |
| 04 | Liste, Akte, Aufgaben und kontextbezogene Hilfe für den Referenzfall verbinden. | Person findet Erklärung, prüft externe Quelle und kehrt ohne Eingabeverlust zurück. |
| 05 | Zweitprüfung, Konfliktanzeige und Auditspur anschließen. | Doppelklick, veralteter Tab, gleiche Person und ungültiger Nachweis führen zu keiner zweiten Entscheidung. |

**Pro Änderung** laufen die [31 Einzeltests](../../../../tests/test_policy.py), [6.000 Zustände](../../../../checks/matrix.py), zehn Reviewfälle, Demo- und Signaturtests sowie neue Integrations-, Rechte- und UI-Tests für den geänderten Ablauf. Neue externe Schritte ohne Anleitung, Fehlerfall und erneute Prüfung blockieren die Auslieferung der Funktion.

**Vor realen Daten** klären Betrieb und Fachteam ERP-Exportformat, Quelle des aktuellen Zahlungsentwurfs, Unabhängigkeit der Kontaktdaten, Benutzergruppen, Aufbewahrung, maximal tolerierbaren Datenverlust und Wiederanlaufzeit. Ohne belastbare Quelle bleibt der jeweilige Befund offen.

**Pilotbericht** nach Erstkonto, Kontowechsel und Bestandskonto aufteilen. Rückrufe pro 100 Erstkontakte, Zeit je Klärung, fehlende Bankantworten, unnötig angehaltene Rechnungen und nachträgliche Änderungen messen. Fachteam bewertet Stichproben auch aus dem Regelprozess. Null tolerierte Fehlzuordnungen von Nachweisen, Selbstbestätigungen oder doppelten Reservierungen in den Abnahmetests. Die synthetische Testmatrix liefert keine reale Erkennungsquote.
