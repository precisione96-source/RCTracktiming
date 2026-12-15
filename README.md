# RRCSA practice times

Searchable archive of practice sessions from the Radio Racing Cars SA timing system (rrcsa.liverc.com/practice).

- `index.html` is the whole app (static page, no build step).
- `data/YYYY-MM.json` holds one month of sessions with every lap; `manifest.json` lists the months.
- `scrape.py` rebuilds data from LiveRC: `python3 scrape.py --months 2` (nightly) or `--full`.
- `.github/workflows/update.yml` runs the scrape every night and commits new data; GitHub Pages serves the site from `main`.
