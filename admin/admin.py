"""
Admin-only operations. Never imported by core/agent.py or tools/tools.py —
this is the structural boundary that keeps the LLM from ever touching
status changes or cross-user data.

Functions:
    list_all_complaints    — every complaint, any user
    change_complaint_status — the only place status is ever mutated
    get_complaint_history   — full audit trail for one complaint
    list_all_sessions       — every session, any user

Also exposes a small CLI for staff use.
"""

import argparse
import sys

from persistence import database
from persistence.models import ComplaintStatus

# Re-exported directly — these already live in persistence/database.py,
# admin.py is the sanctioned (and only) entry point for calling them.
list_all_complaints = database.list_all_complaints
change_complaint_status = database.change_complaint_status
get_complaint_history = database.get_complaint_history
list_all_sessions = database.list_all_sessions


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _cmd_list_complaints(args: argparse.Namespace) -> None:
    status = ComplaintStatus(args.status) if args.status else None
    for c in list_all_complaints(status=status):
        print(f"{c.complaint_number}  [{c.status.value:12}]  user={c.user_id}  updated={c.updated_at}")
        print(f"    {c.description[:120]}")


def _cmd_change_status(args: argparse.Namespace) -> None:
    complaint = change_complaint_status(args.complaint_number, args.status)
    print(f"{complaint.complaint_number} -> {complaint.status.value}")


def _cmd_history(args: argparse.Namespace) -> None:
    rows = get_complaint_history(args.complaint_number)
    if not rows:
        print("No history found for that complaint.")
        return
    for row in rows:
        print(f"[{row.changed_at}] mode={row.mode.value} by={row.changed_by}")
        print(f"  previous: {row.previous_description[:120]}")
        print(f"  new:      {row.new_description[:120]}")
        print()


def _cmd_list_sessions(args: argparse.Namespace) -> None:
    for s in list_all_sessions(user_id=args.user_id):
        status = "active" if s.ended_at is None else f"ended={s.ended_at}"
        print(f"{s.session_id}  user={s.user_id}  started={s.started_at}  {status}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="admin", description="Support agent admin CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list-complaints", help="List all complaints")
    p_list.add_argument("--status", choices=[s.value for s in ComplaintStatus], default=None)
    p_list.set_defaults(func=_cmd_list_complaints)

    p_status = sub.add_parser("change-status", help="Change a complaint's status")
    p_status.add_argument("complaint_number")
    p_status.add_argument("status", choices=[s.value for s in ComplaintStatus])
    p_status.set_defaults(func=_cmd_change_status)

    p_history = sub.add_parser("history", help="Show full edit history for a complaint")
    p_history.add_argument("complaint_number")
    p_history.set_defaults(func=_cmd_history)

    p_sessions = sub.add_parser("list-sessions", help="List all sessions")
    p_sessions.add_argument("--user-id", dest="user_id", default=None)
    p_sessions.set_defaults(func=_cmd_list_sessions)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    sys.exit(main())
