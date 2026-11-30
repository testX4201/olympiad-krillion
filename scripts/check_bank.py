#!/usr/bin/env python3
"""Check the answer-bank files for one prompt (or all). Reads only; writes nothing.

  python3 scripts/check_bank.py <prompt-id>     check data/bank/answers/<prompt-id>/*.json and data/bank/tiers/<prompt-id>.json
  python3 scripts/check_bank.py                 check every prompt that has bank files
  python3 scripts/check_bank.py --list          list prompt ids with their current answer counts

Exit code 1 if anything must be fixed (invalid entries, unknown tier names); duplicates and warnings do not fail.
"""
import json
import sys

import bank


def base():
    if not bank.BASE.exists():
        sys.exit("data/bank/.base.json is missing: the main agent has to run scripts/build_dataset.py once first")
    b = json.load(open(bank.BASE, encoding="utf-8"))
    for p in bank.new_prompts():                    # prompts that exist only as data/bank/prompts/<id>.json so far
        b.setdefault(p["id"], {"title": p.get("title", ""), "matchMode": p.get("matchMode", "text"),
                               "stripSuffixes": p.get("stripSuffixes", []), "answers": p.get("answers", [])})
    return b


def show(title, rows, fmt, limit):
    if not rows:
        return
    print("\n%s: %d" % (title, len(rows)))
    for r in rows[:limit]:
        print("   " + fmt(r))
    if len(rows) > limit:
        print("   ... and %d more (use --all to see every line)" % (len(rows) - limit))


def check(pid, b, limit):
    if pid not in b:
        print("%s: no such prompt. Known ids: %s" % (pid, ", ".join(sorted(b))))
        return False
    answers = [dict(a) for a in b[pid]["answers"]]
    n0 = len(answers)
    try:
        st = bank.merge(pid, answers)
        changed, unknown, bad = bank.apply_tiers(pid, answers)
    except (ValueError, json.JSONDecodeError) as e:
        print("%s: cannot read bank files: %s" % (pid, e))
        return False
    print("=" * 78)
    print("%s  (%s)" % (pid, b[pid]["title"]))
    print("answers before bank: %d   added by bank: %d   total: %d" % (n0, st["added"], len(answers)))
    for fname, f in st["files"].items():
        print("   %-40s %5d entries, %5d added" % (fname, f["entries"], f["added"]))
    counts = {t: sum(1 for a in answers if a["tier"] == t) for t in bank.TIERS}
    print("tiers after bank: " + "  ".join("%s=%d" % (t, counts[t]) for t in bank.TIERS))
    n = len(answers)
    notes = []
    if counts["plankton"] > 10:
        notes.append("plankton has %d answers; the rubric says at most about 8" % counts["plankton"])
    if counts["too_clever"] > 20:
        notes.append("too_clever has %d answers; the rubric says about 5 to 15" % counts["too_clever"])
    if counts["krillion"] < 3:
        notes.append("krillion has %d answers; the rubric says at least 3" % counts["krillion"])
    if n >= 100 and counts["krillion"] > 0.04 * n:
        notes.append("krillion is %.0f%% of answers; the rubric says 1 to 3 in every 100" % (100.0 * counts["krillion"] / n))
    for x in notes:
        print("   note: " + x)
    show("INVALID entries (must fix; these are not added)", st["invalid"], lambda r: "%s: %r: %s" % (r[0], r[1], "; ".join(r[2])), limit)
    show("Tier file names that match no answer (must fix)", unknown, lambda r: repr(r), limit)
    show("Tier file values that are not tiers (must fix)", bad, lambda r: "%r: %r" % r, limit)
    show("Duplicates of an existing answer (skipped; their new spellings were kept as aliases)", st["duplicates"],
         lambda r: "%s: %r is already %r" % r, limit)
    show("Aliases dropped because another answer owns them", st["aliases_dropped"],
         lambda r: "%s: %r alias %r belongs to %r" % r, limit)
    show("Warnings (fix where you can)", st["warnings"], lambda r: "%s: %r: %s" % r, limit)
    if changed:
        print("\ntier corrections applied: %d" % changed)
    return not (st["invalid"] or unknown or bad)


def notice():
    f = bank.BANK / "NOTICE.md"
    if f.exists():
        print("\n" + "!" * 78 + "\n" + f.read_text(encoding="utf-8").strip() + "\n" + "!" * 78 + "\n")


def main():
    notice()
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    limit = 10 ** 9 if "--all" in sys.argv else 15
    b = base()
    if "--list" in sys.argv:
        for pid in sorted(b):
            print("%-26s %5d  %-12s %s" % (pid, len(b[pid]["answers"]), b[pid]["matchMode"], b[pid]["title"]))
        return 0
    if not args:
        have = {d.name for d in (bank.BANK / "answers").iterdir() if d.is_dir()} if (bank.BANK / "answers").is_dir() else set()
        have |= {f.stem for f in (bank.BANK / "tiers").glob("*.json")} if (bank.BANK / "tiers").is_dir() else set()
        args = sorted(have)
        if not args:
            print("no bank files yet")
            return 0
    ok = True
    for pid in args:
        ok = check(pid, b, limit) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    code = main()
    notice()
    sys.exit(code)
