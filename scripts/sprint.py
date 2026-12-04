"""WSL sprint ledger. Run without arguments to see the only actionable task."""

import argparse
import fcntl
import json
import os
import re
import tempfile
from datetime import UTC, datetime
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"
PLAN = DOCS / "sprints.md"
LEDGER = DOCS / "revues-sprints.json"


def transition(current, pending, event):
    if event["task"] != current or not current:
        raise ValueError(f"Tâche attendue : {current or 'aucune'}")
    actor = event["actor"].strip()
    if not actor or not event["evidence"].strip():
        raise ValueError("Auteur et preuve obligatoires")
    action = event["action"]
    if pending is None and action == "submit":
        return False, actor
    if pending is not None and action in {"accept", "reject"}:
        if actor.casefold() == pending.casefold():
            raise ValueError("La revue demande un superviseur distinct de l’auteur")
        return action == "accept", None
    raise ValueError("Transition impossible dans cet état")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "submit", "accept", "reject"],
                        nargs="?", default="status")
    parser.add_argument("task", nargs="?")
    parser.add_argument("--actor")
    parser.add_argument("--evidence")
    args = parser.parse_args()
    ids = re.findall(r"^\| (S\d+\.\d+) \|", PLAN.read_text(encoding="utf-8"), re.M)
    if not ids or len(ids) != len(set(ids)):
        parser.error("Plan vide ou identifiants en double")

    lock = os.open(DOCS, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        events = json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else []
        index = 0
        pending = None
        new_event = None
        if args.action != "status":
            if not (args.task and args.actor and args.evidence):
                parser.error("Renseigner la tâche, --actor et --evidence")
            new_event = {
                "at": datetime.now(UTC).isoformat(), "task": args.task,
                "action": args.action, "actor": args.actor, "evidence": args.evidence,
            }
            events.append(new_event)
        for event in events:
            current = ids[index] if index < len(ids) else None
            try:
                accepted, pending = transition(current, pending, event)
            except ValueError as exc:
                parser.error(str(exc))
            index += int(accepted)
        if new_event:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=DOCS,
                                             delete=False) as output:
                json.dump(events, output, ensure_ascii=False, indent=2)
                output.write("\n")
                output.flush()
                os.fsync(output.fileno())
            os.replace(output.name, LEDGER)
        print(f"{index}/{len(ids)} tâches acceptées")
        if index < len(ids):
            state = "en revue" if pending else "à réaliser"
            print(f"{ids[index]} — {state}")
    finally:
        os.close(lock)


if __name__ == "__main__":
    main()
