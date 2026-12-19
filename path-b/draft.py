"""Path B, step 1: DeepSeek Flash drafts answers for tickets nobody has answered yet.

It reads the handbook in its prompt and answers each ticket. The drafts go
into a spreadsheet for a person to check: nothing becomes training data
until someone approves it.

    python path-b/draft.py data/tickets-unanswered.jsonl -o work/drafts.csv

Reads the key from DIGITSPACE_API_KEY. Any OpenAI-compatible API works with
--base-url and --model.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from finetune_kit.answer import chat
from finetune_kit.data import load

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.answer_format import problems, parse_answer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = [
    "id",
    "ticket",
    "procedure",
    "parts",
    "warranty",
    "escalate",
    "reply",
    "problems",
    "approve",
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("tickets")
    parser.add_argument("-o", "--out", default="work/drafts.csv")
    parser.add_argument("--base-url", default="https://api.digitspace.ai/v1")
    parser.add_argument("--model", default="deepseek-flash")
    parser.add_argument("--prompt", default=str(ROOT / "prompts" / "with-handbook.txt"))
    parser.add_argument(
        "--extra-body",
        help='more request fields as JSON, such as \'{"reasoning_effort": "low"}\'',
    )
    parser.add_argument("--max-tokens", type=int, default=4096)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument(
        "--limit", type=int, help="only the first N tickets, to try it out"
    )
    args = parser.parse_args()

    key = os.environ.get("DIGITSPACE_API_KEY")
    if not key:
        print("Set DIGITSPACE_API_KEY first.")
        return 2
    system = Path(args.prompt).read_text(encoding="utf-8")
    extra = json.loads(args.extra_body) if args.extra_body else None
    tickets = load(args.tickets)[: args.limit]

    def draft(ticket):
        user = [m for m in ticket.prompt if m["role"] != "system"]
        try:
            text = chat(
                args.base_url,
                args.model,
                [{"role": "system", "content": system}, *user],
                key,
                max_tokens=args.max_tokens,
                extra_body=extra,
            )
        except RuntimeError as error:
            return {
                "id": ticket.id,
                "ticket": ticket.question,
                "problems": f"request failed: {error}",
            }
        answer = parse_answer(text)
        row = {
            "id": ticket.id,
            "ticket": ticket.question,
            "problems": "; ".join(problems(answer)) if answer else "not JSON",
        }
        if answer:
            row.update(
                {
                    k: answer.get(k)
                    for k in ("procedure", "warranty", "escalate", "reply")
                }
            )
            row["parts"] = " ".join(answer.get("parts") or [])
        return row

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        rows = list(pool.map(draft, tickets))

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {c: "" if row.get(c) is None else row.get(c) for c in COLUMNS}
            )

    flagged = sum(bool(r["problems"]) for r in rows)
    print(f"{len(rows)} drafts written to {args.out}; {flagged} have problems flagged.")
    print(
        "Next: a person who knows the handbook checks each row, fixes it if needed, and puts yes or no in 'approve'."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
