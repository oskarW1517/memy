# memy

Local meme pipeline (Python 3.14.x). Run from repo root.

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.lock.txt
copy .env.example .env
python launcher.py db init
python launcher.py db status
python launcher.py status
python launcher.py rank
python launcher.py scrape 9gag --persona persona-1 --mode authenticated --limit 10
python launcher.py pipeline --limit 5
python launcher.py dashboard --port 5057
python -m unittest discover -s tests
```

Copy `credentials/accounts.json.example` to `credentials/accounts.json` and edit locally.

- `modules/` pipeline modules (database, browser_manager, scraper, sanitizer, ocr, analyzer, ranking)
- `launcher.py` CLI for every command
- `dashboard/` local Flask UI
- `inputs/` human-maintained config
- `data/` machine-managed media, SQLite, OCR, logs
