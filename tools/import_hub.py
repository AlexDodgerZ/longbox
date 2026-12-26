#!/usr/bin/env python3
"""Add sets from an MSE set hub (a site built from the magictheegg/mse-hub template) to the card pool.

A hub is a GitHub Pages site whose repo holds, for each set, sets/<CODE>-files/<CODE>.json and the card
images in sets/<CODE>-files/img/. lists/all-sets.json names every set on the hub. Only card data is copied
here; the site shows each picture straight from the hub's repo, pinned to the commit that was imported.

  git clone --depth 1 --filter=blob:none --no-checkout https://github.com/<owner>/<owner>.github.io hub
  git -C hub sparse-checkout set --no-cone /lists/ '/sets/*/*.json' && git -C hub checkout

  python3 tools/import_hub.py --repo ../hub --github <owner>/<owner>.github.io            # every set on the hub
  python3 tools/import_hub.py --repo ../hub --github <owner>/<owner>.github.io --set ADC  # chosen sets

Tokens are skipped unless --tokens. A repeat of a card name inside a set is skipped.
"""
import argparse, json, os, re, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from import_set import DATA, fold, slug, write_rows, git


def plain(s):
    """Hub text carries [i]...[/i] style markup; the pool stores plain text."""
    s = re.sub(r"\[/?[a-zA-Z]+\]", "", s or "").replace("\r", "")
    return "\n".join(line.strip() for line in s.split("\n")).strip()


def mana_value(cost):
    total = 0
    for sym in re.findall(r"\{([^}]+)\}", cost or ""):
        parts = sym.upper().split("/")
        nums = [int(p) for p in parts if p.isdigit()]
        total += max(nums) if nums else (0 if parts[0] in ("X", "Y", "Z") else 1)
    return total


def face(c, n=""):
    blocks = [plain(c.get("rules_text" + n)), plain(c.get("special_text" + n))]   # special_text holds loyalty abilities and the like
    shared = plain(c.get("rules_text3"))          # a text box both halves share (fuse and the like); some sets repeat the back face's text here
    if shared and not n and shared not in plain(c.get("rules_text")) and shared not in plain(c.get("rules_text2")):
        blocks.append(shared)
    text = "\n".join(t for t in blocks if t)
    f = {"name": c["card_name" + n].strip(), "cost": c.get("cost" + n) or "", "type": c.get("type" + n) or "", "text": text}
    pt = (c.get("pt" + n) or "").strip()
    if "/" in pt:
        f["pow"], f["tou"] = [x.strip() for x in pt.split("/", 1)]
    if str(c.get("loyalty" + n) or "").strip():
        f["loy"] = str(c["loyalty" + n]).strip()
    if plain(c.get("flavor_text" + n)):
        f["flavor"] = plain(c.get("flavor_text" + n))
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="local clone of the hub's repo")
    ap.add_argument("--github", required=True, help="the hub's repo as owner/name")
    ap.add_argument("--set", action="append", dest="codes", help="set code to import (repeatable; default: every set on the hub)")
    ap.add_argument("--source", help="short id for this hub in the pool (default: the owner's name, lowercased)")
    ap.add_argument("--label", help="name shown for this hub (default: '<owner> set hub')")
    ap.add_argument("--tokens", action="store_true", help="include tokens")
    ap.add_argument("--name", action="append", default=[], metavar="CODE=Name", help="set name to show, when the hub leaves it blank or in capitals (repeatable)")
    a = ap.parse_args()
    given = dict(x.split("=", 1) for x in a.name)
    owner, name = a.github.split("/")
    source = a.source or re.sub(r"[^a-z0-9]", "", owner.lower())
    label = a.label or "%s set hub" % owner
    site = "https://%s/" % name.lower() if name.lower().endswith(".github.io") else "https://%s.github.io/%s/" % (owner.lower(), name)
    commit = git(a.repo, "rev-parse", "HEAD").strip()

    listed = json.load(open(os.path.join(a.repo, "lists", "all-sets.json"), encoding="utf-8-sig"))["sets"]
    names = {s["set_code"]: s.get("set_name") or s["set_code"] for s in listed}
    codes = a.codes or list(names)
    os.makedirs(DATA, exist_ok=True)
    pool_path = os.path.join(DATA, "cards-%s.json" % source)
    pool = {c["id"]: c for c in json.load(open(pool_path, encoding="utf-8"))} if os.path.exists(pool_path) else {}
    sets_path = os.path.join(DATA, "sets.json")
    sets = json.load(open(sets_path, encoding="utf-8")) if os.path.exists(sets_path) else {}

    for code in codes:
        path = os.path.join(a.repo, "sets", "%s-files" % code, "%s.json" % code)
        if not os.path.exists(path):
            sys.exit("No data file for set %s (looked for %s)." % (code, path))
        data = json.load(open(path, encoding="utf-8-sig"))
        if data.get("hidden"):
            print("%s %s is hidden on the hub; skipped." % (source, code))
            continue
        by_position = data.get("image_name") == "position"     # newer hubs name pictures by list position, older ones by number and name
        folder = "sets/%s-files/img/" % code
        files = [os.path.basename(p) for p in git(a.repo, "-c", "core.quotePath=false", "ls-tree", "--name-only", "HEAD", folder).split("\n") if p]
        by_stem = {os.path.splitext(f)[0]: f for f in files}
        cards, seen, skipped, no_img = [], set(), 0, []
        for c in data["cards"]:
            shape = (c.get("shape") or "normal").lower()
            if not (c.get("type") or "").strip() or (not a.tokens and ("token" in shape or c["type"].startswith("Token"))):   # no type line: a reminder card, not a card
                skipped += 1
                continue
            two = bool(c.get("card_name2"))
            rec = face(c)
            if two:
                rec["name"] = "%s // %s" % (c["card_name"].strip(), c["card_name2"].strip())
            if fold(rec["name"]) in seen:
                skipped += 1
                continue
            seen.add(fold(rec["name"]))
            rec.update({
                "id": "%s_%s_%s" % (source, code, slug(rec["name"])), "src": source, "set": code, "num": str(c.get("number", "")),
                "mv": mana_value(c.get("cost")),
                "colors": "".join(x for x in "WUBRG" if x in (c.get("color") or "")),
                "ci": "".join(x for x in "WUBRG" if x in (c.get("color_identity") or "")),
                "rarity": (c.get("rarity") or "").lower(),
                "layout": "transform" if "double" in shape and "modal" not in shape else "modal_dfc" if "double" in shape
                          else "split" if "spli" in shape else shape if two or shape in ("saga", "class", "leveler", "adventure") else "normal",
            })
            if (c.get("artist") or "").strip():
                rec["artist"] = c["artist"].strip()
            stem = str(c.get("position")) if by_position else "%s%s_%s" % (c.get("number"), "t" if "token" in shape else "", c["card_name"])
            if two:
                rec["faces"] = [dict(face(c), num=rec["num"]), dict(face(c, "2"), num=rec["num"])]
                if stem + "_front" in by_stem:
                    rec["faces"][0]["img"] = by_stem[stem + "_front"]
                    if stem + "_back" in by_stem:
                        rec["faces"][1]["img"] = by_stem[stem + "_back"]
                    rec["img"] = rec["faces"][0]["img"]
                if rec["layout"] == "split":
                    rec["cost"] = " // ".join(f["cost"] for f in rec["faces"] if f["cost"])
            if "img" not in rec:
                hit = by_stem.get(stem) or by_stem.get(stem + "_front")
                if not hit and not by_position:        # the hub may have altered punctuation in the file name: fall back to the collector number
                    same = [f for f in files if f.split("_")[0] == str(c.get("number"))]
                    hit = same[0] if len(same) == 1 else None
                if hit:
                    rec["img"] = hit
                else:
                    no_img.append(rec["name"])
            # Hubs store sideways cards (split cards, battles) turned inside an upright picture. Older set files have no flag for it.
            if c.get("rotated") is True or (c.get("rotated") is None and "split" in shape):
                rec["turn"] = 1
                if two and rec["faces"][0].get("img"):
                    rec["faces"][0]["turn"] = 1
            cards.append(rec)

        for old in [i for i, c in pool.items() if c["set"] == code]:
            del pool[old]
        pool.update({c["id"]: c for c in cards})
        sets["%s_%s" % (source, code)] = {
            "src": source, "srcName": label, "code": code, "name": given.get(code) or data.get("name") or names.get(code) or code, "released": "", "setSize": len(cards),
            "base": "https://raw.githubusercontent.com/%s/%s/%s" % (a.github, commit, folder),
            "credit": "%ssets/%s" % (site, code),
        }
        print("%s %s (%s): %d card(s) imported, %d token(s) or repeats skipped. Pool for this hub now %d." % (source, code, sets["%s_%s" % (source, code)]["name"], len(cards), skipped, len(pool)))
        if no_img:
            print("No picture found for: " + "; ".join(no_img))

    write_rows(pool_path, sorted(pool.values(), key=lambda c: (c["set"], c["name"])))
    json.dump(sets, open(sets_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
