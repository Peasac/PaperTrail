"""Write the QR seal labels for every packet to a PDF.

cd backend && python ../scripts/print_labels.py --out ../labels.pdf
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.db.session import session_scope  # noqa: E402
from app.seals.service import labels_pdf  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="labels.pdf")
    p.add_argument("--paper-id", default=None)
    args = p.parse_args()
    import uuid

    with session_scope() as db:
        pdf = labels_pdf(db, uuid.UUID(args.paper_id) if args.paper_id else None)
    Path(args.out).write_bytes(pdf)
    print(f"wrote {args.out} ({len(pdf) // 1024} KB)")


if __name__ == "__main__":
    main()
