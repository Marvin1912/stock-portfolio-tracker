# Monatsbericht auf dem Touch-Kiosk

## Absicht
Der Monatsbericht wird bisher nur als Logzeile ausgegeben und deshalb nicht wahrgenommen. Künftig zeigt
die Portfolio-Kachel auf dem Kiosk an, dass ein neuer Bericht da ist, und öffnet ihn bildschirmfüllend.

## Ziele
- Die Kachel ist farbig hinterlegt, solange der Bericht des letzten abgeschlossenen Monats ungelesen ist.
- Ein Tipp auf die Kachel öffnet den Bericht, auch wenn er schon gelesen ist.
- Ein Button „Home“ führt immer zurück zu `/touch`, auch bei Lade- und Fehlerzuständen.

## Nicht-Ziele
- Kein Versand per E-Mail, keine Auswahl älterer Monate im Kiosk (die gibt es auf der Tracker-Webseite).
- Keine Änderung an der Berechnung des Berichts.

## Ansätze
- **Gewählt: eigene Berichtsseite im Kiosk.** Passt zum Touchscreen und behält den Zurück-Button, wenn der
  Tracker nicht erreichbar ist. Preis: zwei Darstellungen desselben Berichts.
- Verworfen: vorhandene Tracker-Seite öffnen. Weniger Arbeit, aber für den Desktop gebaut und ohne
  Rückweg, wenn der Tracker ausfällt.

## Tracker (`stock-portfolio-tracker`)
- Ein Bericht gilt ab dem 1. des Folgemonats um 08:00 Uhr (Zeitzone des Schedulers) als bereit, also nach
  der Kursaktualisierung um 07:00 Uhr. Davor gilt weiter der Bericht des Vormonats. Das wird beim Abruf
  berechnet, ein verpasster Job kann also keinen Bericht verhindern.
- Neue Tabelle `finance.report_read`: Jahr und Monat als Schlüssel, Zeitpunkt des Lesens.
- `GET /api/v1/portfolio/report/latest`: Zeitraum, Summen, Zeilen je Aktie und `read`. 404 ohne Bestände.
- `POST /api/v1/portfolio/report/{year}/{month}/read`: merkt den Bericht als gelesen. Mehrfaches Aufrufen
  ist erlaubt; ein Monat, der noch nicht bereit ist, ergibt 404.
- Der Monatsjob und `POST /admin/trigger-report` entfallen, weil sie nur eine Logzeile schreiben. Ebenso
  die ungenutzte Einstellung `monthly_report_cron`.

## Frontend (`frontend`)
- **Kachel:** Ist der Bericht ungelesen, bekommt sie eine kräftige Hintergrundfarbe im Violett des
  Portfolios und den Hinweis „Neuer Bericht“. Schlägt nur die Berichtsabfrage fehl oder gibt es keinen
  Bericht, sieht die Kachel aus wie bisher. Ohne Bericht ist sie nicht antippbar.
- **Seite `/touch/report`:** Kopf mit „Home“ und Monat, vier Kennzahlen, darunter eine scrollbare Tabelle mit
  Aktie, Stück, Kurs am Anfang, Kurs am Ende und Differenz in Euro und Prozent.
- Die Differenz heißt „Wertänderung inkl. Käufe/Verkäufe“, weil sie nur Depotwerte vergleicht.
- Als gelesen gilt der Bericht erst, wenn er wirklich angezeigt wird. Schlägt das Merken fehl, bleibt er
  sichtbar, und die Kachel ist weiterhin farbig.
- Nach 5 Minuten ohne Berührung geht es automatisch zurück zu `/touch`.

## Prüfung
- **Tracker:** Tests für den Monatswechsel (1. um 07:59 und 08:00 Uhr, Januar), gelesen und ungelesen,
  doppeltes Merken und fehlende Bestände.
- **Frontend:** Tests für Kachelzustände, Fehlerfälle, das Merken nach der Anzeige, den Home-Button und die
  automatische Rückkehr. Dazu ein Blick auf beide Ansichten im Browser.

## Auslieferung
Ein PR je Repo. Zuerst der Tracker, dann das Frontend. Danach wird die Wiki-Seite des Trackers ergänzt.
