# Jobs

Arbeitsmarkt-Monitoring **50 km Luftlinie um Waiblingen**. `collect_jobs.py` läuft täglich
(`.github/workflows/collect.yml`, 08:17 UTC) und schreibt `data/` sowie
`arbeitsmarkt_auswertung.xlsx`.

## Raumbezug: Waiblingen, 50 km

- Auswertung: BA-Abfrage `wo=Waiblingen`, `umkreis=50` (`waiblingen_50km`).
- **Archiv** (nicht in der Excel): die alten Suchgebiete
  (`ARCHIV_REGIONS`: Waiblingen 30 km, Backnang 25/10 km, Aalen 30 km,
  Fellbach 8 km) werden täglich weiter abgefragt und ungefiltert in
  `data/archiv_jobs_log.csv`, `archiv_snapshots.csv` und
  `archiv_berufe.csv` gespeichert. Beim ersten Lauf übernimmt das
  Archiv-Log die Altstellen dieser Suchgebiete aus `jobs_log.csv`
  (first_seen ab Juli 2026). Abschalten mit Umgebungsvariable `ARCHIV=0`;
  ein Ausfall des Archivs bricht den Datenlauf nicht ab.
- Derselbe Arbeitsortfilter gilt für BA, den Import der Karriereseiten und
  **sämtliche Stellen-Auswertungen** (Excel, Branchen, Arbeitgeber, Standzeiten,
  Zeitreihen und `data/stellen_alle.csv`). Schwäbisch Gmünd liegt innerhalb,
  Heidenheim außerhalb des Radius.
- Mittelpunkt: 48.8324° N, 9.3164° E. Berechnung der Luftlinie mit Haversine
  in `umkreis.py`. Da die alten Logs keine Straßenkoordinaten enthalten,
  dienen Orts-/PLZ-Koordinaten als Näherung für den Arbeitsort. Bei mehreren
  erkannten Standorten müssen alle innerhalb liegen; unklare, fehlende und
  überregionale Ortsangaben werden nicht als lokale Stellen gezählt.
- `data/umkreis_pruefung.csv` dokumentiert je Quell-Ortsangabe die Anzahl,
  den Status und die Entfernung (innerhalb: größte, außerhalb: kleinste
  Entfernung der zugeordneten Koordinaten). Die Datei enthält auch die
  ausgeschlossenen Orte, damit die Filterung überprüfbar bleibt.
- Geodaten: [GeoNames](https://www.geonames.org/),
  [DE-Postleitzahlorte](https://download.geonames.org/export/zip/DE.zip),
  **CC BY 4.0**. `data/geo_orte.json` liegt versioniert im Repository;
  die täglichen Läufe benötigen keinen Geocoding-Dienst. Aktualisierung:
  `pip install requests`, danach `python tools/geo_daten.py`.

### Bestehende Daten und Zeitreihen

Die bisherigen Rohdaten (`jobs_log.csv`, `scrapjobs_log.csv`, `snapshots.csv`,
`berufe.csv` sowie `data_historie/`) bleiben erhalten. Die Auswertung liest
sie gefiltert ein. Abgeleitete Dateien und Excel werden neu erzeugt:

```bash
python collect_jobs.py --nur-auswertung
```

Alte Summen je Suchgebiet enthalten keine Arbeitsorte und lassen sich nicht
nachträglich exakt auf 50 km zuschneiden. Deshalb werden die alten
Zeitreihen aus den gefilterten Einzelstellen zwischen `first_seen` und
`last_seen` **näherungsweise rekonstruiert**. Sichtbarkeitslücken und die
damals unvollständige räumliche Suchabdeckung lassen sich damit nicht
beheben. Alte überlappende Suchgebietssummen werden weder addiert noch
hochgerechnet.

Künftige Läufe speichern `data/jobs_beobachtungen.csv` mit den tatsächlich
an jedem Tag geladenen Stellen. `data/snapshots_50km.csv` (inklusive
`methode`) und `data/berufe_50km.csv` bilden die Auswertungsgrundlage.
Auch leere neue Tagesergebnisse bleiben null. Ein erneuter Tageslauf
ersetzt die Beobachtungen dieses Tages. API-Limits können die Abdeckung
weiterhin begrenzen; gezählt werden nur geladene, örtlich zuordenbare Stellen.
Der Methodenwechsel steht im Excel-Blatt **Zeitreihe**; Veränderungen über
die Umstellung hinweg sind nicht als reine Arbeitsmarktentwicklung zu deuten.

`arbeitsmarkt_historie.xlsx` beginnt mit dem Blatt **Analyse**
(`historie_analyse.py`): automatisch formulierte Kernaussagen,
Kreisvergleich, Arbeitslosenquote, Beschäftigungsindex, Anteil 60+,
Strukturwandel nach Wirtschaftszweigen seit 2019 und Arbeitslose je
gemeldeter Stelle (Agentur Waiblingen). Danach folgt das Blatt
**Grafiken** (`historie_grafiken.py`, aufgebaut wie das Blatt „Branchen“
der Stellen-Excel): 11 nummerierte Diagramme, u. a. Schere Arbeitslose/
Beschäftigte, Quoten nach Personengruppen, Gewinner/Verlierer nach
Wirtschaftszweig (grün/rot), Branchenmix und Altersstruktur als
100-%-Flächen, Bevölkerung nach Alter sowie Engpass und Vorjahres-
veränderung je Berufssegment. Alles wird bei jedem Lauf neu aus
`data_historie/` berechnet.

Amtliche Arbeitslosen-, Bevölkerungs- und Beschäftigtenzahlen liegen nur
für ganze Kreise/Agenturbezirke vor. Sie sind ausdrücklich als **separate
Vergleichsdaten, keine 50-km-Statistik** gekennzeichnet, auch in
`arbeitsmarkt_historie.xlsx`.

## Wochenbericht

Der Sonntagslauf speichert die aggregierte regionale Bestandsaufnahme in
`data/wochenstaende.json`. Der erste erfolgreiche Lauf der Folgewoche erzeugt
das erste Excel-Blatt und aktualisiert `data/wochenberichte.json` (52 Wochen).
Die App liest dieselben Zahlen. Die Startberichte KW 48–50 stammen aus den
Sonntagsständen f35bd01, 676e054 und 0fae3f8. Bei fehlendem Sonntagsstand
wird eine Rekonstruktion gekennzeichnet. Bei wechselnder Quellenabdeckung
entfallen Prozentvergleiche. Neu erfasst bezeichnet die erste Beobachtung
in den Daten. Eine neu angebundene Quelle kann sehr viele ältere Anzeigen liefern.

Das öffentliche Repository enthält im Wochenarchiv ausschließlich aggregierte
Zahlen und daraus formulierte Hinweise. Einzelne App-Treffer fließen nur im
Speicher ein. Deren Titel, Arbeitgeber und Arbeitsort werden normalisiert und
gegen den regionalen Bestand und die Börsenstichprobe abgeglichen. Zusätzliche
Treffer verändern keine regulären Zeitreihen. Qualifikationen und Arbeitsformen
sind Nennungen aus Titeln und verfügbaren Merkmalen, keine zwingenden Anforderungen.

Die Actions-Secrets `BOERSEN_URL` (direkter HTTPS-Ursprung der App) und
`MARKET_SYNC_TOKEN` (identisch zum Server) aktivieren den geschützten Export
über `/api/market-sync`. Der Lauf liest die letzte abgeschlossene Woche in
Seiten von höchstens fünf Datenpaketen. Ohne Token oder bei einem Lesefehler
bleiben die App-Zahlen unbekannt und es erfolgt keine Nachsuche.
`python collect_jobs.py --nur-auswertung` unterbindet die Synchronisierung.

Bei einem belegten Ausfall von BA oder Karriereseiten mit Vergleichswert oder
bei eingeschränkter Abdeckung und weniger als der Hälfte des Medians der
vier vollständigen Vorwochen darf nur montags das am stärksten betroffene
Segment ergänzt werden. Vorhandene zusätzliche Treffer reduzieren die Lücke.
Maximal zwei Google-Anfragen pro Kalenderwoche, kalkuliert mit je 0,015 USD.
Die Kosten der Montagsnachsuche werden dem abgeschlossenen Bericht zugeordnet.
Der Server reserviert die Woche vor dem Abruf. Bei unklarem Ausgang erfolgt
keine automatische Wiederholung. Die Preiskalkulation ersetzt keine Rechnung.

## Börsen-APIs (Stichprobe)

Der tägliche Lauf in der App fragt Adzuna ab. Das Berufssegment rotiert
über 14 Tage. Automatische Apify-Starts entfallen. Historische Daten bleiben
erhalten. `api_quellen.py` liest den öffentlichen Tagesexport unter
`<BOERSEN_URL>/api/boersen-export?seit=JJJJ-MM-TT`.

- `data/api_jobs_log.csv` (je Stelle) und `data/api_laeufe.csv` (je Quelle und
  Tag: Treffer, Kosten, Status). Hier greift der 50-km-Filter (`umkreis.py`).
- Excel-Blatt **Börsen-Stichprobe**: Stellen je Branche, Anteil „nicht in
  BA-Daten“ (gleicher Arbeitgeber und Titel wie bei der BA = Dublette), je
  Börse, alle Stellen, Kostenübersicht.
- **Keine Hochrechnung:** die Stichprobe fließt weder in Summen noch in
  Zeitreihen ein, sondern zeigt, was an der BA vorbeiläuft.
- Fehlt `BOERSEN_URL` oder ist die App nicht erreichbar, wird übersprungen.
- Prüfen ohne Schreiben: `python api_quellen.py --dry-run`.

## Quellen

- **BA-Jobsuche**: `data/jobs_log.csv`, `berufe.csv`, `snapshots.csv`.
- **Karriereseiten regionaler Arbeitgeber**: aus dem Repo
  [ScrapJobs](https://github.com/Penetrationpasi-hub/ScrapJobs) (`stellen.json`)
  → `data/scrapjobs_log.csv` (`first_seen`/`last_seen` aus ScrapJobs selbst,
  `aktiv` = steht in der aktuellen `stellen.json`) und `data/scrapjobs_stand.json`.
  Ist `stellen.json` älter als 2 Tage, erscheint im Actions-Log eine Warnung.

## Gemeinsame Auswertung: `data/stellen_alle.csv`

Wird bei jedem Lauf komplett neu aus beiden Logs gebaut. Jede Stelle im
50-km-Radius steht genau einmal darin; die Quell-Logs bleiben vollständig.

| Spalte | Inhalt |
|---|---|
| `stellen_id` | `BA:<refnr>` oder `SJ:<id>` |
| `herkunft` | `BA`, `Karriereseite` oder `beide` |
| `ba_refnr`, `scrapjobs_id` | Schlüssel in den Quell-Logs |
| `titel`, `arbeitgeber`, `ort` | wie in der Quelle (bei `beide`: BA) |
| `kreis` | Landkreis aus dem Arbeitsort (`orte.py`), überschneidungsfrei |
| `ba_suchgebiet` | BA-Suchgebiet (Umkreissuche), nur BA-Stellen |
| `beruf`, `beruf_quelle` | BA-Beruf; für Karriereseiten über gleichen Titel in den BA-Daten (`Titel-Abgleich`), sonst leer (`offen`) |
| `branche`, `branche_quelle` | BA-Berufssegment (siehe „Branchen“ unten) aus dem Beruf, sonst aus Stichwörtern im Titel, sonst übliche Berufshauptgruppe des Arbeitgebers in den BA-Daten |
| `hauptgruppe` | KldB-2010-Berufshauptgruppe (2-Steller), aus der `branche` abgeleitet wird |
| `url` | Link zur Karriereseite (nur bei Karriereseiten-Stellen) |
| `first_seen`, `last_seen`, `standzeit_tage` | bei `beide` der gemeinsame Zeitraum |
| `offen` | `ja`, wenn am BA-Stichtag gesehen oder in der aktuellen `stellen.json` |

**Doppelte** (gleiche Stelle bei der BA und auf der Karriereseite): gleicher
Arbeitgeber (ohne Rechtsform, ein Name im anderen enthalten), gleicher Titel
(ohne m/w/d), Zeiträume höchstens 14 Tage auseinander. Jede BA-Stelle wird
höchstens einer Karriereseiten-Stelle zugeordnet.

**Kreise**: neue Gemeinden in `orte.py` (`KREISE`) ergänzen; nicht erkannte
Orte landen in „andere Region“.

In der Excel: Blätter **Gesamt-Übersicht** (offene Stellen je Kreis, Branche,
Arbeitgeber nach Herkunft) und **Alle Stellen** (alle offenen Stellen, mit
Filter). Die übrigen BA-Blätter bleiben reine BA-Zahlen.

## Branchen (Blatt „Branchen“)

Einteilung nach der offiziellen **Klassifikation der Berufe 2010 (KldB 2010)**
der Bundesagentur für Arbeit, zusammengefasst wie in der BA-Statistik
(Methodenbericht „Berufssektoren und Berufssegmente“):

| Segment | Berufshauptgruppen |
|---|---|
| S11 Land-, Forst- und Gartenbauberufe | 11, 12 |
| S12 Fertigungsberufe | 21, 22, 23, 24, 28, 93 |
| S13 Fertigungstechnische Berufe | 25, 26, 27 |
| S14 Bau- und Ausbauberufe | 31, 32, 33, 34 |
| S21 Lebensmittel- und Gastgewerbeberufe | 29, 63 |
| S22 Medizinische u. nicht-medizinische Gesundheitsberufe | 81, 82 |
| S23 Soziale und kulturelle Dienstleistungsberufe | 83, 84, 91, 94 |
| S31 Handelsberufe | 61, 62 |
| S32 Berufe in Unternehmensführung und -organisation | 71 |
| S33 Unternehmensbezogene Dienstleistungsberufe | 72, 73, 92 |
| S41 IT- und naturwissenschaftliche Dienstleistungsberufe | 41, 42, 43 |
| S51 Sicherheitsberufe | 01, 53 |
| S52 Verkehrs- und Logistikberufe | 51, 52 |
| S53 Reinigungsberufe | 54 |

Dieselben Segmentnamen wie in `data_historie/ba_berufe.csv`, daher stehen
im Blatt Stellen und Arbeitslose je Segment nebeneinander (Engpass-Kennzahl
„Arbeitslose je gemeldeter Stelle“, Agentur Waiblingen).

Woher der KldB-Code eines Berufs kommt (Blatt „Branchen-Zuordnung“, Spalte
„Zuordnung über“):

1. **Hand**: `data/beruf_kldb_manuell.csv` (Spalten `beruf,kldb`, z. B.
   `Industriemechaniker/in,25102`) – Korrekturen, haben Vorrang.
2. **KldB**: `data/beruf_kldb.csv`, automatisch über die BERUFENET-API
   (`tools/kldb_zuordnung.py`, läuft im Datenlauf vor der Auswertung, je
   Lauf höchstens `KLDB_MAX` = 400 neue Berufe, häufigste zuerst).
3. **Stichwort**: Rückfall in `branchen.py` (`REGELN`, Schlüsselwörter →
   Berufshauptgruppe), solange ein Beruf noch nicht nachgeschlagen ist, und
   für freie Titel der Karriereseiten.
4. **offen**: keine Zuordnung → „Keine Angabe“.

Alles wird bei jedem Lauf aus den Rohdaten neu gerechnet; Korrekturen wirken
rückwirkend. Diagnose der BERUFENET-Antworten: Workflow „Daten sammeln“ von
Hand starten mit Haken bei `kldb_probe`.

## Tests

```bash
python -m pytest -q
```
