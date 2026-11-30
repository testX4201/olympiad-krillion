"""The answer-bank overlay in data/bank/: extra answers, tier corrections and new prompts written by content workers.

Shared by build_dataset.py (which merges it) and check_bank.py (which validates it without writing anything).

  data/bank/answers/<prompt-id>/*.json   arrays of {canonical, tier, detail, aliases?, source?}
  data/bank/tiers/<prompt-id>.json       {canonical: tier} corrections, applied last
  data/bank/prompts/<prompt-id>.json     a whole new prompt (same keys as the dicts in curated_prompts.py)
"""
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "bank"
BASE = BANK / ".base.json"          # written by build_dataset.py: every prompt's answers before the overlay
TIERS = ["plankton", "too_clever", "schooler", "rare", "deep_cut", "krillion"]
MAX_SHORT = 32                      # every answer needs one form this short: there are 25 seconds to type it
MAX_DETAIL = 160


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def norm(s):
    """The game matcher's normalisation (same as build_dataset.norm)."""
    s = fold(s).lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def loose(s):
    """norm() that also ignores possessives and a leading 'the': Ptolemy's theorem == Ptolemy theorem."""
    s = fold(s).lower().replace("\u2019", "'")
    s = re.sub(r"'s\b", "", s)
    s = re.sub(r"s'(?=\s|$)", "s", s)
    return re.sub(r"^the ", "", norm(s))


def keys_of(form):
    return {k for k in (norm(form), loose(form)) if k}


def forms(e):
    return [e["canonical"]] + list(e.get("aliases") or [])


def entry_problems(e):
    """Reasons an entry cannot be used at all."""
    if not isinstance(e, dict):
        return ["not an object"]
    out = []
    c = e.get("canonical")
    if not isinstance(c, str) or not norm(c):
        out.append("no canonical")
    if e.get("tier") not in TIERS:
        out.append("tier %r is not one of %s" % (e.get("tier"), "/".join(TIERS)))
    d = e.get("detail")
    if not isinstance(d, str) or not d.strip():
        out.append("no detail")
    al = e.get("aliases")
    if al is not None and (not isinstance(al, list) or any(not isinstance(x, str) for x in al)):
        out.append("aliases must be a list of strings")
    return out


def entry_warnings(e):
    out = []
    if min(len(f) for f in forms(e)) > MAX_SHORT:
        out.append("no form of at most %d characters" % MAX_SHORT)
    if len(e["detail"].strip()) > MAX_DETAIL:
        out.append("detail is %d characters (limit %d)" % (len(e["detail"].strip()), MAX_DETAIL))
    if not str(e.get("source") or "").strip():
        out.append("no source")
    return out


def answer_files(pid):
    d = BANK / "answers" / pid
    out = []
    if d.is_dir():
        for f in sorted(d.glob("*.json")):
            data = json.load(open(f, encoding="utf-8"))
            if not isinstance(data, list):
                raise ValueError("%s: expected a JSON array" % f)
            out.append((f.name, data))
    return out


def merge(pid, answers):
    """Append the bank answers for prompt `pid` to `answers` in place. Returns what happened.

    An entry whose canonical is already known (as a canonical or an alias) is not added; its other spellings are kept
    as extra aliases of the answer it duplicates. An alias that already belongs to a different answer is dropped.
    """
    owner = {}
    for a in answers:
        for f in forms(a):
            for k in keys_of(f):
                owner.setdefault(k, a)
    st = {"added": 0, "duplicates": [], "aliases_absorbed": 0, "aliases_dropped": [], "invalid": [], "warnings": [],
          "files": {}}
    for fname, data in answer_files(pid):
        n0 = st["added"]
        for e in data:
            probs = entry_problems(e)
            if probs:
                st["invalid"].append((fname, str(e.get("canonical") if isinstance(e, dict) else e)[:60], probs))
                continue
            canon = e["canonical"].strip()
            ck = keys_of(canon)
            hit = next((owner[k] for k in ck if k in owner), None)
            if hit is not None:
                st["duplicates"].append((fname, canon, hit["canonical"]))
                for al in e.get("aliases") or []:
                    ak = keys_of(al.strip())
                    if ak and not any(k in owner for k in ak):
                        hit.setdefault("aliases", []).append(al.strip())
                        for k in ak:
                            owner[k] = hit
                        st["aliases_absorbed"] += 1
                continue
            new = {"canonical": canon, "tier": e["tier"], "detail": e["detail"].strip()}
            mine = set(ck)
            aliases = []
            for al in e.get("aliases") or []:
                al = al.strip()
                ak = keys_of(al)
                if not ak or ak <= mine:
                    continue
                other = next((owner[k] for k in ak if k in owner), None)
                if other is not None:
                    st["aliases_dropped"].append((fname, canon, al, other["canonical"]))
                    continue
                aliases.append(al)
                mine |= ak
            if aliases:
                new["aliases"] = aliases
            for k in mine:
                owner[k] = new
            for w in entry_warnings(dict(e, aliases=aliases)):
                st["warnings"].append((fname, canon, w))
            answers.append(new)
            st["added"] += 1
        st["files"][fname] = {"entries": len(data), "added": st["added"] - n0}
    return st


def tier_overrides(pid):
    f = BANK / "tiers" / (pid + ".json")
    if not f.exists():
        return {}
    data = json.load(open(f, encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("%s: expected a JSON object {canonical: tier}" % f)
    return data


def apply_tiers(pid, answers):
    """Apply data/bank/tiers/<pid>.json in place. Returns (changed, unknown names, bad tiers)."""
    ov = tier_overrides(pid)
    by_key = {}
    for a in answers:
        for k in keys_of(a["canonical"]):
            by_key.setdefault(k, a)
    changed, unknown, bad = 0, [], []
    for name, tier in ov.items():
        if tier not in TIERS:
            bad.append((name, tier))
            continue
        a = next((by_key[k] for k in keys_of(name) if k in by_key), None)
        if a is None:
            unknown.append(name)
            continue
        if a["tier"] != tier:
            a["tier"] = tier
            changed += 1
    return changed, unknown, bad


def new_prompts():
    d = BANK / "prompts"
    out = []
    if d.is_dir():
        for f in sorted(d.glob("*.json")):
            p = json.load(open(f, encoding="utf-8"))
            p.setdefault("id", f.stem)
            p.setdefault("answers", [])
            out.append(p)
    return out
