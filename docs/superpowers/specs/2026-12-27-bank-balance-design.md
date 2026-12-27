# Kontostand und Gesamtvermögen

## Absicht
Das Portfolio zeigt bisher nur Wertpapiere und Krypto. Künftig soll auch der Stand des Bankkontos zählen.
Er steht als Schlusssaldo (`CLBD`) in den CAMT-Dateien, wird beim Import aber bisher ignoriert.

## Ziele
- Der CAMT-Import speichert den Schlusssaldo je Konto und Datum.
- Die Portfolio-Seite zeigt den neuesten Kontostand mit seinem Datum und die Summe als Gesamtvermögen.

## Nicht-Ziele
- Depotwert, Charts, Monatsbericht, Bitcoin-Anteil und Touch-Dashboard bleiben unverändert.
- Kein Verlaufsdiagramm des Kontostands. Die Daten dafür entstehen aber ab jetzt.
- Kein PDF-Import, keine manuelle Eingabe, keine Kontrolle über den Anfangssaldo (`OPBD`).

## Was nicht passieren darf
- Gehalt oder Miete erscheinen als Kursgewinn oder -verlust.
- Ein veralteter Kontostand sieht aus wie ein aktueller.

## Ansätze
Darstellung:
- **Gewählt (Marvin): eigene Zeile und neue Summe „Gesamtvermögen“.** Der Depotwert bleibt vergleichbar.
- Verworfen: Kontostand im Portfoliowert. Nur eine Zahl, aber Kontobewegungen verfälschen Chart und Bericht.

Übergabe zwischen den Apps (Vorschlag):
- **Gewählt: Das Backend schreibt eine Tabelle, die Portfolio-App liest sie.** Beide nutzen produktiv dieselbe
  Datenbank, dasselbe Schema und denselben Benutzer. Preis: Die Portfolio-App hängt an einer fremden Tabelle.
- Verworfen: REST-Schnittstelle im Backend. Sauberer getrennt, aber die Seite hinge dann davon ab, dass das
  Backend läuft.

## Backend (`backend`, Module `camt` und `costs`)
- Neue Flyway-Migration in `costs`: Tabelle `finance.account_balance` mit Konto (IBAN, sonst die andere
  Kontokennung), Saldodatum, Betrag und Währung sowie den üblichen Zeitstempeln. Konto und Datum sind
  zusammen eindeutig.
- Gelesen wird je Bericht nur der Saldo mit Code `CLBD`. Ein Saldo im Soll wird negativ gespeichert. Enthält
  das Datum eine Uhrzeit, zählt nur der Tag. Fehlt die Währung am Konto, gilt die des Betrags.
- Gespeichert wird in derselben Transaktion wie die Buchungen. Ein erneuter Import überschreibt den Wert
  desselben Kontos und Tages.
- Dateien ohne `CLBD` werden wie bisher importiert.
- Beträge und IBANs erscheinen nicht im Log.
- `POST /camt-entries` (nur Analyse) speichert weiterhin nichts.

## Portfolio-App (`stock-portfolio-tracker`)
- Je Konto zählt der Saldo mit dem neuesten Datum, unabhängig von der Reihenfolge der Importe.
- Die Tabelle gehört dem Backend. Alembic legt sie nicht an und verändert sie nicht.
- Der Kontostand wird bei jedem Seitenaufruf gelesen, außerhalb des Fünf-Minuten-Caches der Depotwerte.
- Fremdwährungen werden wie bei den Wertpapieren in Euro umgerechnet.
- Der Kopfbereich zeigt zusätzlich, passend zu den englischen Texten der Seite:

  ```
  Total Portfolio Value | Bank Account       | Total Assets  | Positions | Last Refresh
  25000.00 EUR          | 2500.00 EUR        | 27500.00 EUR  | 12        | 2026-12-27
                        | as of 2026-11-30   |               |           |
  ```

- Bei mehreren Konten steht dort die Summe mit dem ältesten der Saldodaten.
- Ist der Saldo älter als 35 Tage, wird das Datum farblich hervorgehoben.
- Ohne gespeicherten Saldo oder ohne die Tabelle sieht die Seite aus wie heute.
- Fehlt der Depotwert, wird der Kontostand gezeigt, aber kein Gesamtvermögen.

## Einführung
1. Backend zuerst ausliefern, damit die Tabelle existiert, danach die Portfolio-App.
2. Den neuesten Auszug erneut importieren, dann erscheint der erste Kontostand.
3. Ältere Auszüge nur für Monate erneut importieren, deren Buchungen schon in `finance.booking` stehen. Bei
   älteren Monaten vorher prüfen, ob der Import die gespeicherten Kosten verändern würde.

## Tests
- Backend: `CLBD` neben `OPBD`, Soll-Saldo, Datei ohne Saldo, Datum mit Uhrzeit, erneuter Import, Rollback
  zusammen mit den Buchungen. Dazu ein Integrationstest über den ganzen Import.
- Portfolio-App: neuester Saldo je Konto, mehrere Konten, Fremdwährung, kein Saldo, fehlende Tabelle, alter
  Saldo, fehlender Depotwert. Depotwert und Bitcoin-Anteil bleiben mit und ohne Kontostand gleich.

## Dem Umsetzenden überlassen
Klassennamen, Aufteilung der Services und die genaue Gestaltung im Kopfbereich.
