# Stock Portfolio Tracker

## UI

The templates use the shared [ui-styles](https://github.com/Marvin1912/ui-styles) library, so the
app looks like the Angular frontend. `app/static/ui-styles.css` is an unchanged copy of its
`dist/ui-styles.css` (currently commit `010c10a`, the one the frontend uses). To update it:

```bash
cp ../ui-styles/dist/ui-styles.css app/static/
```

Layout and everything the library leaves to the app is in `app/static/app.css`, the chart colours
are in `app/static/charts.js`.

## UI tests

```bash
./e2e.sh          # test in a headless browser, then remove the containers
./e2e.sh --keep   # same, but leave the app running
```

This needs nothing but Docker. It starts the app twice, with demo data
(<http://localhost:8010>) and with an empty database (<http://localhost:8011>), clicks through all
pages and stores screenshots in `e2e/screenshots`. The stack is separate from `docker-compose.yml`
and its database is thrown away.
