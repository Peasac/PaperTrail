#!/usr/bin/env bash
# Reset the demo to a known state: fresh database, fresh witness, demo clock at zero,
# then load the cast, the physical chain, the question bank, insiders, paper v1 and booklets.
#
#   bash scripts/demo_reset.sh            # database from DATABASE_URL, witness file
#
# The witness must be reset too: it remembers checkpoints from the old database,
# and a wiped database looks exactly like rewritten history (verify would fail).
set -euo pipefail
cd "$(dirname "$0")/.."

WITNESS_DB="${WITNESS_DB:-witness/data/witness.db}"
rm -f "$WITNESS_DB"
echo "witness store cleared ($WITNESS_DB); restart the witness service if it is running"

cd backend
alembic downgrade base
alembic upgrade head
python -m app.cli seed
echo "done: restart the API so it reloads the (zero) demo clock"
