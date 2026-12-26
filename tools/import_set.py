#!/usr/bin/env python3
"""Add cards from a format's public asset repo to the card pool (site/data/cards-<source>.json).

A source is a local clone of a format's repo (Revolution, MSEM). Each ships an MTGJSON-style data
file and rendered card images at img/<SET>/<number>.jpg. Only card data is copied here; the site
shows each picture straight from the source repo, pinned to the commit that was imported.

  python3 tools/import_set.py --source rev --repo ../revolution --set VST
  python3 tools/import_set.py --source rev --repo ../revolution --set VST --names lists/vst.txt

Without --names the whole set is imported. With --names only the listed cards are (one name per
line; "1x " counts and "# comments" are ignored). A name that doesn't match is reported with the
closest names in the set, and nothing is written unless --allow-missing is given.

For a format that reprints its own cards, import its sets oldest first with --first-printing, so a
card is kept only from the first set it appeared in. --originals-only is for reprint sets (Masters):
it keeps only cards that no regular set of the format contains. --shared-with SRC is for a set that
another format in the pool also has: matching cards are not added twice, the existing card is marked
as belonging to both formats.
"""
import argparse, difflib, json, os, re, subprocess, sys, unicodedata

SOURCES = {
    "rev": {"label": "Revolution", "data": "AllSetsEternal.json", "github": "cajunwritescode/Revolution"},
    "msem": {"label": "MSEM", "data": "AllSets.json", "github": "cajunwritescode/MSEM"},
}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "site", "data")


def fold(s):
    """Lowercase, strip accents and punctuation: the key used to match names."""
    s = unicodedata.normalize("NFKD", s.replace("\u2019", "'")).encode("ascii", "ignore").decode()
    s = s.lower().replace("&", " and ").replace("'", "")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def slug(s):
    return fold(s).replace(" ", "-")


def clean_name(name, code):
    parts = [re.sub(r"_%s$" % re.escape(code), "", p.strip()) for p in name.split("//")]
    return " // ".join(parts)


def clean_text(s):
    s = (s or "").replace("\u200b", "").replace("\r", "")
    return "\n".join(line.rstrip() for line in s.split("\n")).strip()


def face(c, code):
    f = {
        "name": clean_name(c.get("faceName") or c["name"], code),
        "cost": c.get("manaCost") or "",
        "type": c.get("type") or "",
        "text": clean_text(c.get("text")),
    }
    for src, dst in (("power", "pow"), ("toughness", "tou"), ("loyalty", "loy")):
        if c.get(src) not in (None, ""):
            f[dst] = str(c[src])
    fl = clean_text(c.get("flavor"))
    if fl and fl != f["text"] and not f["text"].startswith(fl):
        f["flavor"] = fl
    return f


def build(set_obj, code, source):
    groups, order = {}, []
    for c in set_obj["cards"]:
        key = c["id"]
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(c)
    cards, used = [], {}
    for key in order:
        faces = sorted(groups[key], key=lambda c: c.get("side") or "a")
        front = faces[0]
        rec = face(front, code)
        rec["name"] = clean_name(front["name"], code) if len(faces) > 1 or "//" in front["name"] else rec["name"]
        promo = rec["name"].endswith("_PRO")  # promo printing of a card also in the set
        if promo:
            rec["name"] = rec["name"][:-4]
            rec["promo"] = True
        base = "%s_%s_%s%s" % (source, code, slug(rec["name"]), "-promo" if promo else "")
        n = used.get(base, 0)
        used[base] = n + 1
        rec["id"] = base if n == 0 else "%s-%d" % (base, n + 1)
        rec.update({
            "src": source, "set": code, "num": str(front.get("number", "")),
            "mv": front.get("manaValue", front.get("convertedManaCost", 0)) or 0,
            "colors": "".join(x for x in "WUBRG" if x in (front.get("colors") or [])),
            "ci": "".join(x for x in "WUBRG" if x in (front.get("colorIdentity") or [])),
            "rarity": front.get("rarity") or "",
            "layout": front.get("layout") or "normal",
        })
        for k in ("artist", "designer"):
            if front.get(k):
                rec[k] = front[k]
        if len(faces) > 1:
            rec["faces"] = [dict(face(f, code), num=str(f.get("number", ""))) for f in faces]
            if rec["layout"] == "split":
                rec["text"] = "\n//\n".join(f["text"] for f in rec["faces"])
                rec["type"] = " // ".join(dict.fromkeys(f["type"] for f in rec["faces"]))
                rec["cost"] = " // ".join(f["cost"] for f in rec["faces"] if f["cost"])
        cards.append(rec)
    # Alternate printings of a card already in the set are flagged like promos and skipped by default:
    # "Name (Something)" showcase or preview versions, and repeats of a name.
    plain = lambda c: re.sub(r"\s*\([^()]*\)$", "", c["name"])
    num = lambda c: int(re.sub(r"\D", "", c["num"]) or 0)
    canon = {}
    for c in sorted(cards, key=lambda c: (bool(c.get("promo")), plain(c) != c["name"], "\u2605" in c["name"], c["rarity"] == "special", num(c))):
        if not c.get("promo") and fold(plain(c)) not in canon:
            canon[fold(plain(c))] = c["id"]
    for c in cards:
        if canon.get(fold(plain(c))) != c["id"]:
            c["promo"] = True
    return cards


def read_names(path):
    out = []
    for line in open(path, encoding="utf-8"):
        line = line.split("#")[0].strip()
        line = re.sub(r"^\d+x?\s+", "", line)
        if line:
            out.append(line)
    return out


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), check=True, capture_output=True, text=True).stdout


def write_rows(path, rows):
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in rows) + "\n]\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True, choices=SOURCES)
    ap.add_argument("--repo", required=True, help="local clone of the source's asset repo")
    ap.add_argument("--set", required=True, dest="code")
    ap.add_argument("--names", help="text file of card names to import (default: whole set)")
    ap.add_argument("--allow-missing", action="store_true")
    ap.add_argument("--promos", action="store_true", help="include promo and alternate printings in a whole-set import")
    ap.add_argument("--first-printing", action="store_true", help="skip cards another set of this source already put in the pool")
    ap.add_argument("--originals-only", action="store_true", help="skip cards that any expert, bundle or champions set of the source contains")
    ap.add_argument("--shared-with", metavar="SRC", help="skip cards the same set of another pooled source has, and mark those as shared")
    a = ap.parse_args()
    src = SOURCES[a.source]

    data = json.load(open(os.path.join(a.repo, src["data"]), encoding="utf-8"))["data"]
    if a.code not in data:
        sys.exit("No set %s in %s. Sets: %s" % (a.code, a.source, " ".join(data)))
    set_obj = data[a.code]
    cards = build(set_obj, a.code, a.source)
    set_size = sum(1 for c in cards if not c.get("promo"))

    if a.names:
        index = {}
        for c in sorted(cards, key=lambda c: bool(c.get("promo"))):
            for nm in [c["name"]] + [f["name"] for f in c.get("faces", [])]:
                index.setdefault(fold(nm), c)
        picked, missing = {}, []
        for nm in read_names(a.names):
            c = index.get(fold(nm))
            if c:
                picked[c["id"]] = c
            else:
                near = difflib.get_close_matches(fold(nm), list(index), n=3, cutoff=0.6)
                missing.append((nm, [index[k]["name"] for k in near]))
        for nm, near in missing:
            print("NOT FOUND: %s%s" % (nm, "  (closest: %s)" % "; ".join(near) if near else ""))
        if missing and not a.allow_missing:
            sys.exit("%d name(s) not found; nothing written." % len(missing))
        cards = list(picked.values())
    elif not a.promos:
        cards = [c for c in cards if not c.get("promo")]

    os.makedirs(DATA, exist_ok=True)
    pool_path = os.path.join(DATA, "cards-%s.json" % a.source)
    pool = {c["id"]: c for c in json.load(open(pool_path, encoding="utf-8"))} if os.path.exists(pool_path) else {}
    notes = []
    if a.originals_only:
        regular = set()
        for code, s in data.items():
            if code != a.code and s.get("type") in ("expert", "bundle", "champions"):
                for c in s["cards"]:
                    for nm in (c["name"], c.get("faceName") or ""):
                        regular.add(fold(re.sub(r"\s*\([^()]*\)$", "", clean_name(nm, code).replace("_PRO", ""))))
        n = len(cards)
        cards = [c for c in cards if fold(c["name"]) not in regular and not any(fold(f["name"]) in regular for f in c.get("faces", []))]
        notes.append("%d reprints left out" % (n - len(cards)))
    if a.first_printing:
        earlier = {fold(c["name"]) for c in pool.values() if c["set"] != a.code}
        for f in os.listdir(DATA):          # cards this source shares with another one count as already here
            if f.startswith("cards-") and f != os.path.basename(pool_path):
                earlier |= {fold(c["name"]) for c in json.load(open(os.path.join(DATA, f), encoding="utf-8"))
                            if a.source in c.get("also", []) and c["set"] != a.code}
        n = len(cards)
        cards = [c for c in cards if fold(c["name"]) not in earlier]
        notes.append("%d already in the pool from an earlier set" % (n - len(cards)))
    if a.shared_with:
        other_path = os.path.join(DATA, "cards-%s.json" % a.shared_with)
        other = json.load(open(other_path, encoding="utf-8"))
        twin = {fold(c["name"]): c for c in other if c["set"] == a.code}
        shared = [c for c in cards if fold(c["name"]) in twin]
        for c in shared:
            t = twin[fold(c["name"])]
            t["also"] = sorted(set(t.get("also", [])) | {a.source})
        if shared:
            write_rows(other_path, other)
            cards = [c for c in cards if fold(c["name"]) not in twin]
            notes.append("%d shared with %s" % (len(shared), a.shared_with))

    # Pictures stay in the source repo. Record each one's file name; the set records where they live.
    commit = git(a.repo, "rev-parse", "HEAD").strip()
    have = {os.path.basename(p) for p in git(a.repo, "ls-tree", "--name-only", "HEAD", "img/%s/" % a.code).split("\n") if p}
    def find(num):
        for n in dict.fromkeys([num, re.sub(r"[a-z]$", "", num)]):
            for ext in ("jpg", "png", "jpeg"):
                if "%s.%s" % (n, ext) in have:
                    return "%s.%s" % (n, ext)
    no_img = []
    for c in cards:
        for f in ([c] if "faces" not in c else c["faces"]):
            name = find(f["num"])
            if name:
                f["img"] = name
        if "faces" in c:
            if c["faces"][0].get("img"):
                c["img"] = c["faces"][0]["img"]
            if len({f.get("img") for f in c["faces"]}) == 1:
                for f in c["faces"]:
                    f.pop("img", None)
        if "img" not in c:
            no_img.append(c["name"])

    new = sum(1 for c in cards if c["id"] not in pool)
    pool.update({c["id"]: c for c in cards})
    write_rows(pool_path, sorted(pool.values(), key=lambda c: (c["src"], c["set"], c["name"])))

    sets_path = os.path.join(DATA, "sets.json")
    sets = json.load(open(sets_path, encoding="utf-8")) if os.path.exists(sets_path) else {}
    if cards or "%s_%s" % (a.source, a.code) in sets:
      sets["%s_%s" % (a.source, a.code)] = {
        "src": a.source, "srcName": src["label"], "code": a.code,
        "name": set_obj.get("name", a.code), "released": set_obj.get("releaseDate", ""), "setSize": set_size,
        "base": "https://raw.githubusercontent.com/%s/%s/img/%s/" % (src["github"], commit, a.code),
        "credit": "https://github.com/%s" % src["github"],
      }
    json.dump(sets, open(sets_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    print("%s %s: %d card(s) imported (%d new, %d updated)%s. Pool now %d." % (
        a.source, a.code, len(cards), new, len(cards) - new, "; " + ", ".join(notes) if notes else "", len(pool)))
    if no_img:
        print("No picture found for: " + "; ".join(no_img))


if __name__ == "__main__":
    main()
