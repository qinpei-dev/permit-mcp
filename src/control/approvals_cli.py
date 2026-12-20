"""Reviewer CLI: decide pending actions outside the Agent's MCP session."""

import argparse
import json
import os
from pathlib import Path

from .approvals import ApprovalStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Review actions waiting for approval")
    parser.add_argument("--db", default=os.getenv("PERMITMCP_DB"), help="approval database (default: PERMITMCP_DB)")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list", help="show pending actions")
    commands.add_parser("log", help="show the audit log")
    for name in ("approve", "reject"):
        commands.add_parser(name).add_argument("action_id")
    args = parser.parse_args()
    if not args.db or not Path(args.db).is_file():
        parser.error("set --db or PERMITMCP_DB to an existing approval database")

    store = ApprovalStore(args.db)
    if args.command in {"list", "log"}:
        for item in store.pending() if args.command == "list" else store.audit():
            print(json.dumps(item, ensure_ascii=False))
        return
    if not store.review(args.action_id, args.command == "approve"):
        raise SystemExit(f"not pending: {store.status(args.action_id) or 'unknown action'}")
    print(f"{args.command}: {args.action_id}")


if __name__ == "__main__":
    main()
