#!/usr/bin/env bash
# Reset the demo to a known state: fresh database, fresh witness, demo clock at zero,
# then load the cast and the physical chain (and P2's seeds once they exist).
#
#   bash scripts/demo_reset.sh            # local: Postgres from DATABASE_URL, witness file
#   bash scripts/demo_reset.sh --docker   # docker compose stack
#
# The witness must be reset too: it remembers checkpoints from the old database,
# and a wiped database looks exactly like rewritten history (verify would fail).
set -euo pipefail
cd "$(dirname "$0")/.."

if [[ "${1:-}" == "--docker" ]]; then
  docker compose stop backend witness
  docker compose rm -f witness
  docker volume rm "$(basename "$PWD" | tr '[:upper:]' '[:lower:]')_witnessdata" 2>/dev/null || true
  docker compose up -d db
  docker compose run --rm backend sh -c "alembic downgrade base && alembic upgrade head && python -m app.cli seed"
  docker compose up -d witness backend
  exit 0
fi

WITNESS_DB="${WITNESS_DB:-witness/data/witness.db}"
rm -f "$WITNESS_DB"
echo "witness store cleared ($WITNESS_DB); restart the witness service if it is running"

cd backend
alembic downgrade base
alembic upgrade head
python -m app.cli seed
echo "done: restart the API so it reloads the (zero) demo clock"
