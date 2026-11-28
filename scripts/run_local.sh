#!/usr/bin/env bash
# PaperTrail: run the whole demo on macOS / Linux with SQLite (no Docker).
#   bash scripts/run_local.sh          # start
#   bash scripts/run_local.sh --reset  # fresh data, then start
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ -d "$ROOT/.venv" ] || python3 -m venv "$ROOT/.venv"
. "$ROOT/.venv/bin/activate"
pip install -q -e "$ROOT/backend[dev]"
command -v tesseract >/dev/null || echo "Note: Tesseract OCR not found; photo leaks need it (brew install tesseract tesseract-lang / apt install tesseract-ocr tesseract-ocr-hin)"
[ -f "$ROOT/.env" ] || cp "$ROOT/.env.example" "$ROOT/.env"
export DATABASE_URL="sqlite:///$ROOT/backend/dev.db" WITNESS_DB="$ROOT/witness/data/witness.db" WITNESS_URL="http://localhost:8100"
# the demo's exposure cap moved from 20% to 35% (four translators share every block)
sed -i.bak 's#^EXPOSURE_CAP_PCT=20[[:space:]]*$#EXPOSURE_CAP_PCT=35#' "$ROOT/.env" && rm -f "$ROOT/.env.bak"
# same database for commands run from another terminal (scripts/scan.py, python -m app.cli ...)
if grep -q '^DATABASE_URL=' "$ROOT/.env"; then
  sed -i.bak "s#^DATABASE_URL=.*#DATABASE_URL=$DATABASE_URL#" "$ROOT/.env" && rm -f "$ROOT/.env.bak"
else
  printf 'DATABASE_URL=%s\n' "$DATABASE_URL" | cat - "$ROOT/.env" > "$ROOT/.env.tmp" && mv "$ROOT/.env.tmp" "$ROOT/.env"
fi
cd "$ROOT/backend" && python -m app.cli keys --write
if [ "${1:-}" = "--reset" ] || [ ! -f "$ROOT/backend/dev.db" ]; then
  rm -f "$ROOT/backend/dev.db" "$WITNESS_DB"; alembic upgrade head; python -m app.cli seed
else
  alembic upgrade head  # keep an existing database up to date after a pull
fi
python -m app.cli models --check  # which matching and OCR engines are in use
(cd "$ROOT/frontend" && npm install --no-audit --no-fund)  # picks up new packages after a pull
(cd "$ROOT/witness" && uvicorn app:app --port 8100 >/tmp/pt-witness.log 2>&1 &)
(cd "$ROOT/backend" && uvicorn app.main:app --port 8000 >/tmp/pt-api.log 2>&1 &)
(cd "$ROOT/frontend" && npm run dev >/tmp/pt-ui.log 2>&1 &)
sleep 6; echo "UI http://localhost:5173   API http://localhost:8000/docs"
