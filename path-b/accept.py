"""Path B, step 2: turn the drafts a person approved into training examples.

    python path-b/accept.py work/drafts.csv data/tickets-unanswered.jsonl \
        --exclude work/splits/test.jsonl -o work/approved.jsonl

Only rows marked yes in 'approve' are used, as the person left them (fixes
included). Every approved answer is checked against the format again.

--exclude drops tickets from customers in the locked test set: their
drafts are near-copies of test cases, and training on them would make the
test meaningless.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

from finetune_kit.data import load, write

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.answer_format import problems  # noqa: E402

YES, NO = {"yes", "y", "1", "true"}, {"no", "n", "0", "false"}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("drafts")
    parser.add_argument("tickets")
    parser.add_argument("-o", "--out", default="work/approved.jsonl")
    parser.add_argument(
        "--exclude", help="the locked test set; its customers' tickets are left out"
    )
    args = parser.parse_args()

    tickets = {t.id: t for t in load(args.tickets)}
    test_customers = (
        {t.extra["meta"]["customer"] for t in load(args.exclude)}
        if args.exclude
        else set()
    )

    approved, skipped, unreviewed, invalid, leaked = [], 0, [], [], 0
    with open(args.drafts, encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            mark = row["approve"].strip().lower()
            if mark in NO:
                skipped += 1
                continue
            if mark not in YES:
                unreviewed.append(row["id"])
                continue
            ticket = tickets[row["id"]]
            if ticket.extra["meta"]["customer"] in test_customers:
                leaked += 1
                continue
            answer = {
                "procedure": row["procedure"].strip() or None,
                "parts": row["parts"].split(),
                "warranty": row["warranty"].strip(),
                "escalate": row["escalate"].strip() or None,
                "reply": row["reply"].strip(),
            }
            wrong = problems(answer)
            if wrong:
                invalid.append(f"{row['id']}: {'; '.join(wrong)}")
                continue
            ticket.completion = [
                {"role": "assistant", "content": json.dumps(answer, ensure_ascii=False)}
            ]
            approved.append(ticket)

    if unreviewed:
        print(
            f"{len(unreviewed)} rows have no yes or no in 'approve', such as {unreviewed[:3]}. Review them first."
        )
        return 1
    if invalid:
        print("These approved rows don't follow the format; fix them in the sheet:")
        print("\n".join(f"  {line}" for line in invalid))
        return 1

    write(args.out, approved)
    print(f"{len(approved)} approved examples written to {args.out}")
    print(
        f"{skipped} rejected; {leaked} left out because their customer is in the locked test set."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
