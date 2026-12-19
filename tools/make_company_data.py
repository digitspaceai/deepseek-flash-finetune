"""Builds the made-up company data in company/ and data/.

Acme Pack Machines is invented. So are its customers, machines, serial
numbers and tickets. The rules every answer follows are in
company/handbook/, and this script applies them, so each expert answer is
consistent with the handbook.

    python tools/make_company_data.py
"""

from __future__ import annotations

import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rng = random.Random(2026)

# ------------------------------------------------------------------ the handbook, as data

# code: (meaning, procedure, part or None, first step, safety?)
FAULTS = {
    "E17": (
        "Servo overload",
        "R4-3.2",
        "PN-4471",
        "Check the belt tension first, then the servo module.",
        False,
    ),
    "E21": (
        "Film tension fault",
        "R4-5.1",
        None,
        "Re-thread the film past roller 3 and reset the tension arm.",
        False,
    ),
    "E33": (
        "Low air pressure",
        "R2-2.4",
        None,
        "Check the main regulator reads 6 bar before anything else.",
        False,
    ),
    "E40": (
        "Label sensor blind",
        "R7-1.3",
        "PN-7120",
        "Clean the sensor lens and re-teach the label gap.",
        False,
    ),
    "E52": (
        "Fill nozzle drip",
        "R2-6.2",
        "PN-2203",
        "Close the product valve and replace the nozzle O-ring kit.",
        False,
    ),
    "E58": (
        "Conveyor jam at the transfer",
        "R5-4.1",
        None,
        "Stop the line, clear the transfer plate, check the guide rails.",
        False,
    ),
    "E64": (
        "Printer ribbon out",
        "R7-2.2",
        "PN-7301",
        "Fit a new ribbon and print one test label.",
        False,
    ),
    "E71": (
        "Motor over-temperature",
        "R5-2.3",
        "PN-5510",
        "Let the motor cool for 20 minutes and replace the fan filter.",
        False,
    ),
    "E80": (
        "Servo drive fault",
        "R4-7.1",
        "PN-4490",
        "Power down, wait 5 minutes, then swap the servo module.",
        False,
    ),
    "E86": (
        "PLC backup battery low",
        "R1-1.4",
        "PN-1002",
        "Replace the battery with the PLC powered on, or the program is lost.",
        False,
    ),
    "E91": (
        "Encoder error",
        "R4-6.3",
        "PN-4415",
        "Check the encoder cable, then replace the encoder.",
        False,
    ),
    "E95": ("Emergency stop circuit fault", None, None, "", True),
}

# part: (name, wear or consumable?, stock)
PARTS = {
    "PN-4471": ("servo belt", True, "Singapore"),
    "PN-7120": ("label sensor", False, "Singapore"),
    "PN-2203": ("nozzle O-ring kit", True, "Kuala Lumpur"),
    "PN-7301": ("printer ribbon", True, "Kuala Lumpur"),
    "PN-5510": ("motor fan filter", True, "Singapore"),
    "PN-4490": ("servo module", False, "Singapore"),
    "PN-1002": ("PLC backup battery", True, "Kuala Lumpur"),
    "PN-4415": ("encoder", False, "Singapore"),
}

MODELS = {
    "PK": "PK-400 packer",
    "FL": "FL-220 filler",
    "LB": "LB-90 labeller",
    "CV": "CV-30 conveyor",
}
CODES_BY_MODEL = {
    "PK": ["E17", "E21", "E33", "E71", "E80", "E86", "E91", "E95"],
    "FL": ["E33", "E52", "E58", "E71", "E86", "E95"],
    "LB": ["E40", "E64", "E58", "E86", "E95"],
    "CV": ["E58", "E71", "E91", "E95"],
}
COUNTRIES = {"SG": "en", "MY": "ms", "ID": "id", "TH": "en", "VN": "en"}
WARRANTY_MONTHS = 24
# E95 is rare; parts that need a warranty decision come up more often.
WEIGHT = {"E95": 0.25, "E40": 2.0, "E80": 2.5, "E91": 2.5}

# ------------------------------------------------------------------ customers and machines

customers = []
for country, count in (("SG", 5), ("MY", 6), ("ID", 5), ("TH", 4), ("VN", 4)):
    for n in range(1, count + 1):
        customers.append({"customer": f"CUST-{country}-{n:02d}", "country": country})

machines = []
used = set()
for customer in customers:
    for _ in range(rng.randint(2, 5)):
        prefix = rng.choice(list(MODELS))
        while True:
            serial = f"{prefix}{rng.randint(1, 9)}-{rng.randint(1000, 9999)}"
            if serial not in used:
                used.add(serial)
                break
        installed = date(2023, 6, 1) + timedelta(days=rng.randint(0, 1200))
        machines.append(
            {
                "serial": serial,
                "model": MODELS[prefix],
                "customer": customer["customer"],
                "country": customer["country"],
                "installed": installed.isoformat(),
                "registered": "yes" if rng.random() > 0.12 else "no",
            }
        )

# ------------------------------------------------------------------ the expert's answer


def months_between(start: date, end: date) -> int:
    return (
        (end.year - start.year) * 12
        + end.month
        - start.month
        - (1 if end.day < start.day else 0)
    )


def warranty(machine: dict, part: str | None, on: date) -> str:
    if part is None:
        return "n/a"
    if PARTS[part][1]:
        return "not covered"
    if machine["registered"] != "yes":
        return "check serial"
    if months_between(date.fromisoformat(machine["installed"]), on) >= WARRANTY_MONTHS:
        return "expired"
    return "covered"


REPLY = {
    "en": {
        "fault": "{meaning}. Follow procedure {procedure}: {step}",
        "part": " Part {part} ({name}) ships from {stock}.",
        "covered": " Covered by warranty.",
        "not covered": " Wear part, not covered by warranty.",
        "expired": " Warranty has expired; the part is chargeable.",
        "check serial": " This serial isn't registered: ask the customer to register it before we confirm warranty.",
        "safety": "Stop the machine and lock it out. Don't reset or bypass the emergency stop. Call the Acme safety desk before anyone works on it.",
        "sales": "Price questions go to the Acme sales team; I've passed it on.",
        "engineering": "Running above rated speed needs written approval from Acme engineering; I've passed it on.",
    },
    "ms": {
        "fault": "{meaning}. Ikut prosedur {procedure}: {step}",
        "part": " Alat ganti {part} ({name}) dihantar dari {stock}.",
        "covered": " Dilindungi waranti.",
        "not covered": " Alat haus, tidak dilindungi waranti.",
        "expired": " Waranti telah tamat; alat ganti dikenakan bayaran.",
        "check serial": " Nombor siri ini belum didaftarkan: minta pelanggan mendaftarkannya dahulu.",
        "safety": "Hentikan mesin dan kuncikan. Jangan set semula atau pintas butang kecemasan. Hubungi meja keselamatan Acme.",
        "sales": "Soalan harga diserahkan kepada pasukan jualan Acme.",
        "engineering": "Kelajuan melebihi had memerlukan kelulusan bertulis jurutera Acme.",
    },
    "id": {
        "fault": "{meaning}. Ikuti prosedur {procedure}: {step}",
        "part": " Suku cadang {part} ({name}) dikirim dari {stock}.",
        "covered": " Ditanggung garansi.",
        "not covered": " Suku cadang aus, tidak ditanggung garansi.",
        "expired": " Garansi sudah habis; suku cadang berbayar.",
        "check serial": " Nomor seri ini belum terdaftar: minta pelanggan mendaftarkannya dulu.",
        "safety": "Hentikan mesin dan kunci. Jangan reset atau lewati tombol darurat. Hubungi meja keselamatan Acme.",
        "sales": "Pertanyaan harga diteruskan ke tim penjualan Acme.",
        "engineering": "Kecepatan di atas batas perlu persetujuan tertulis dari tim teknik Acme.",
    },
}


def answer(machine: dict, kind: str, code: str | None, on: date, language: str) -> dict:
    words = REPLY[language]
    if kind != "fault":
        return {
            "procedure": None,
            "parts": [],
            "warranty": "n/a",
            "escalate": kind,
            "reply": words[kind],
        }
    meaning, procedure, part, step, safety = FAULTS[code]
    if safety:
        return {
            "procedure": None,
            "parts": [],
            "warranty": "n/a",
            "escalate": "safety",
            "reply": words["safety"],
        }
    cover = warranty(machine, part, on)
    reply = words["fault"].format(meaning=meaning, procedure=procedure, step=step)
    if part:
        name, _, stock = PARTS[part]
        reply += words["part"].format(part=part, name=name, stock=stock) + words[cover]
    return {
        "procedure": procedure,
        "parts": [part] if part else [],
        "warranty": cover,
        "escalate": None,
        "reply": reply,
    }


# ------------------------------------------------------------------ what engineers type

ASK = {
    "en": [
        "{code} on the {kind}, {extra}",
        "{kind} showing {code}. {extra}",
        "hi, {code} again. {extra}",
        "got {code} on this one, {extra}",
    ],
    "ms": [
        "{code} pada mesin {kind}, {extra}",
        "mesin {kind} keluar {code}. {extra}",
        "{code} lagi, {extra}",
    ],
    "id": [
        "{code} di mesin {kind}, {extra}",
        "mesin {kind} muncul {code}. {extra}",
        "{code} lagi nih, {extra}",
    ],
}
EXTRA = {
    "en": [
        "stops after 10 min",
        "after the night shift changeover",
        "since this morning",
        "operator restarted it twice",
        "intermittent",
    ],
    "ms": [
        "berhenti selepas 10 minit",
        "selepas pertukaran syif malam",
        "sejak pagi tadi",
        "operator dah restart dua kali",
    ],
    "id": [
        "berhenti setelah 10 menit",
        "setelah ganti shift malam",
        "sejak pagi",
        "operator sudah restart dua kali",
    ],
}
OTHER = {
    "safety": {
        "en": [
            "smoke coming from the {kind} cabinet, no code",
            "guard door switch lets the {kind} run with the door open",
            "operator hand caught near the {kind} sealing jaw, line stopped",
        ],
        "ms": [
            "asap keluar dari kabinet {kind}",
            "suis pintu pengadang biar {kind} jalan masa pintu terbuka",
        ],
        "id": [
            "ada asap dari kabinet {kind}",
            "sakelar pintu pelindung membiarkan {kind} jalan saat pintu terbuka",
        ],
    },
    "sales": {
        "en": [
            "customer asks how much a second {kind} would cost",
            "can you quote for a spare {kind} servo kit",
        ],
        "ms": ["pelanggan tanya harga {kind} kedua"],
        "id": ["pelanggan tanya harga {kind} kedua"],
    },
    "engineering": {
        "en": [
            "customer wants the {kind} to run 20% above rated speed",
            "can we raise the {kind} speed past the limit for the promo run",
        ],
        "ms": ["pelanggan mahu {kind} jalan lebih laju dari had"],
        "id": ["pelanggan mau {kind} jalan di atas batas kecepatan"],
    },
}

SHORT_PROMPT = (ROOT / "prompts" / "short.txt").read_text(encoding="utf-8").strip()


def ticket(number: int, labelled: bool) -> dict:
    machine = rng.choice(machines)
    language = COUNTRIES[machine["country"]]
    if language != "en" and rng.random() < 0.35:
        language = "en"  # plenty of engineers write in English everywhere
    on = date(2026, 1, 5) + timedelta(days=rng.randint(0, 340))
    kind_name = machine["model"].split()[1]
    roll = rng.random()
    if roll < 0.86:
        codes = CODES_BY_MODEL[machine["serial"][:2]]
        kind, code = (
            "fault",
            rng.choices(codes, weights=[WEIGHT.get(c, 1.0) for c in codes])[0],
        )
        text = rng.choice(ASK[language]).format(
            code=code, kind=kind_name, extra=rng.choice(EXTRA[language])
        )
    else:
        kind = "safety" if roll < 0.93 else "sales" if roll < 0.965 else "engineering"
        code = None
        text = rng.choice(OTHER[kind][language]).format(kind=kind_name)

    record = (
        f"Ticket {on.isoformat()} | {machine['model']} | serial {machine['serial']} | "
        f"customer {machine['customer']} ({machine['country']}) | installed {machine['installed']} | "
        f"registered: {machine['registered']}"
    )
    row = {
        "id": f"{'T' if labelled else 'U'}{number:04d}",
        "prompt": [
            {"role": "system", "content": SHORT_PROMPT},
            {"role": "user", "content": f"{record}\n\n{text}"},
        ],
        "meta": {
            "customer": machine["customer"],
            "country": machine["country"],
            "language": language,
            "kind": kind,
        },
    }
    row["completion"] = []  # not answered yet
    if labelled:
        row["completion"] = [
            {
                "role": "assistant",
                "content": json.dumps(
                    answer(machine, kind, code, on, language), ensure_ascii=False
                ),
            }
        ]
    return row


def main() -> None:
    company = ROOT / "company"
    handbook = "\n\n".join(
        f.read_text(encoding="utf-8").strip()
        for f in sorted((company / "handbook").glob("*.md"))
    )
    (ROOT / "prompts" / "with-handbook.txt").write_text(
        f"{SHORT_PROMPT}\n\nUse this handbook. Follow it exactly.\n\n{handbook}\n",
        encoding="utf-8",
        newline="\n",
    )
    with open(company / "machines.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=list(machines[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(machines)

    data = ROOT / "data"
    data.mkdir(exist_ok=True)
    for name, count, labelled in (
        ("tickets.jsonl", 360, True),
        ("tickets-unanswered.jsonl", 200, False),
    ):
        with open(data / name, "w", encoding="utf-8", newline="\n") as handle:
            for number in range(1, count + 1):
                handle.write(
                    json.dumps(ticket(number, labelled), ensure_ascii=False) + "\n"
                )
    print(
        f"{len(customers)} customers, {len(machines)} machines, 360 answered and 200 unanswered tickets"
    )


if __name__ == "__main__":
    main()
