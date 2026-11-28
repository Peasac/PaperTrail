"""Command line helpers.

python -m app.cli keys [--write]   generate MASTER_KEY, QR_HMAC_KEY and the Ed25519 seed
python -m app.cli seed             cast, physical chain, bank, insiders, paper v1, booklets
python -m app.cli checkpoint       create a ledger checkpoint now
python -m app.cli verify           verify the ledger chain and checkpoints
python -m app.cli calibrate        Red Team calibration of the attribution threshold
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import secrets
import sys

from app.core.config import REPO_ROOT

KEY_NAMES = ("MASTER_KEY_B64", "QR_HMAC_KEY_B64", "LEDGER_ED25519_PRIVATE_B64")


def cmd_keys(write: bool) -> None:
    keys = {name: base64.b64encode(secrets.token_bytes(32)).decode() for name in KEY_NAMES}
    if not write:
        for k, v in keys.items():
            print(f"{k}={v}")
        return
    env_path = REPO_ROOT / ".env"
    if not env_path.exists():
        env_path.write_text((REPO_ROOT / ".env.example").read_text(encoding="utf-8"))
    text = env_path.read_text(encoding="utf-8")
    filled = []
    for k, v in keys.items():
        # only fill blank values; never overwrite existing keys (that would orphan data)
        pattern = re.compile(rf"^{k}=[ \t]*(#.*)?$", re.MULTILINE)
        if pattern.search(text):
            text = pattern.sub(f"{k}={v}", text, count=1)
            filled.append(k)
        elif not re.search(rf"^{k}=", text, re.MULTILINE):
            text += f"\n{k}={v}\n"
            filled.append(k)
    if "JWT_SECRET=change-me" in text:
        text = text.replace("JWT_SECRET=change-me", f"JWT_SECRET={secrets.token_urlsafe(32)}")
        filled.append("JWT_SECRET")
    env_path.write_text(text, encoding="utf-8")
    os.chmod(env_path, 0o600)
    print(f"Filled {', '.join(filled) or 'nothing (keys already set)'} in {env_path}")


def cmd_seed() -> None:
    from app.db.session import session_scope
    from app.platform.service import seed_cast
    from app.seals.generator import seed_chain

    with session_scope() as db:
        added = seed_cast(db)
    print("cast:", json.dumps(added))
    with session_scope() as db:
        chain = seed_chain(db)
    print("physical chain:", json.dumps(chain))
    from app.dna.loader import seed_all

    with session_scope() as db:
        p2 = seed_all(db)
    print("bank, insiders, papers:", json.dumps(p2))
    from sqlalchemy import select

    from app.attribution.service import TAU_KEY
    from app.db import models

    with session_scope() as db:
        if db.get(models.AppState, TAU_KEY) is None:
            from app.redteam.service import calibrate

            admin = db.scalar(select(models.User).where(models.User.role == "admin"))
            assert admin is not None
            out = calibrate(db, admin, n=200, target=0.001, seed=1)
            print("attribution threshold:", json.dumps(out))


def cmd_calibrate(n: int, write: bool) -> None:
    """Re-run the Red Team calibration; --write also records tau in .env."""
    from sqlalchemy import select

    from app.db import models
    from app.db.session import session_scope
    from app.redteam.service import calibrate

    with session_scope() as db:
        admin = db.scalar(select(models.User).where(models.User.role == "admin"))
        assert admin is not None
        out = calibrate(db, admin, n=n, target=0.001, seed=1)
    print(json.dumps(out))
    if write:
        env_path = REPO_ROOT / ".env"
        text = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
        line = f"ATTRIBUTION_TAU_LOG10={out['tau_log10']}"
        if re.search(r"^ATTRIBUTION_TAU_LOG10=.*$", text, re.MULTILINE):
            text = re.sub(r"^ATTRIBUTION_TAU_LOG10=.*$", line, text, count=1, flags=re.MULTILINE)
        else:
            text += f"\n{line}\n"
        env_path.write_text(text, encoding="utf-8")
        print(f"wrote {line} to {env_path}")


def cmd_checkpoint() -> None:
    from app.db.session import session_scope
    from app.ledger.service import create_checkpoint

    with session_scope() as db:
        cp = create_checkpoint(db)
        print("no new events" if cp is None else f"checkpoint {cp.from_seq}..{cp.to_seq}")


def cmd_verify() -> int:
    from app.db.session import session_scope
    from app.ledger.service import verify

    with session_scope() as db:
        result = verify(db)
    print(result.model_dump_json(indent=2))
    return 0 if result.ok else 1


def cmd_pubkey() -> None:
    from app.core.security import public_key_b64

    print(public_key_b64())


def cmd_models(download: bool, check: bool) -> int:
    from app.radar import engines

    if download:
        print(f"Downloading {engines.MODEL_REPO} into {engines.model_dir()} (once, needs internet)")
        try:
            print(f"Saved: {engines.download()}")
        except Exception as exc:  # noqa: BLE001 - report and fail cleanly
            print(f"Could not download the model: {exc}")
            return 1
    if check or not download:
        st = engines.status()
        for part in ("matching", "ocr"):
            print(f"{st[part]['label']}  ({st[part]['detail']})")
        print(
            "Invisible watermark (TrustMark): "
            + (
                "installed, not wired in"
                if engines._installed("trustmark")
                else "not installed in this build"
            )
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keys", help="generate secret keys")
    k.add_argument("--write", action="store_true", help="fill blank keys in the repo-root .env")
    sub.add_parser("seed", help="load demo data")
    sub.add_parser("checkpoint", help="create a ledger checkpoint")
    sub.add_parser("verify", help="verify the ledger")
    sub.add_parser("pubkey", help="print the ledger public key")
    c = sub.add_parser("calibrate", help="calibrate the attribution threshold (Red Team)")
    c.add_argument("--n", type=int, default=1000)
    c.add_argument("--write", action="store_true", help="also write ATTRIBUTION_TAU_LOG10 to .env")
    m = sub.add_parser("models", help="matching / OCR engines: check, or download the model")
    m.add_argument("--download", action="store_true", help="fetch the embedding model once")
    m.add_argument("--check", action="store_true", help="print which engines are active")
    args = p.parse_args(argv)
    if args.cmd == "keys":
        cmd_keys(args.write)
    elif args.cmd == "seed":
        cmd_seed()
    elif args.cmd == "checkpoint":
        cmd_checkpoint()
    elif args.cmd == "verify":
        return cmd_verify()
    elif args.cmd == "calibrate":
        cmd_calibrate(args.n, args.write)
    elif args.cmd == "pubkey":
        cmd_pubkey()
    elif args.cmd == "models":
        return cmd_models(args.download, args.check)
    return 0


if __name__ == "__main__":
    sys.exit(main())
