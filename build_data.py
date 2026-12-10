#!/usr/bin/env python3
"""
Harrylife Bricks Manager - data builder.

Downloads the full LEGO catalogue (every set, minifig, part, colour and
set inventory) from Rebrickable's free daily database dumps and turns it
into compact JSON files the website loads.

Usage:
  python build_data.py              # download from Rebrickable, write ./data
  python build_data.py --src DIR    # use CSV(.gz) files already in DIR
"""
import argparse, csv, gzip, io, json, os, sys, time, urllib.request
from collections import defaultdict

BASE = "https://cdn.rebrickable.com/media/downloads/"
FILES = ["themes", "colors", "part_categories", "parts", "sets", "minifigs",
         "inventories", "inventory_parts", "inventory_minifigs", "inventory_sets"]
SHARDS = 256
SET_IMG = "https://cdn.rebrickable.com/media/sets/"
PART_IMG = "https://cdn.rebrickable.com/media/parts/"

csv.field_size_limit(10**9)


def shard_of(key: str) -> int:
    h = 0
    for ch in key:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return h % SHARDS


def rows(src, name):
    """Yield dict rows for one Rebrickable table."""
    data = None
    if src:
        for fn in (name + ".csv.gz", name + ".csv"):
            p = os.path.join(src, fn)
            if os.path.exists(p):
                with open(p, "rb") as f:
                    data = f.read()
                if fn.endswith(".gz"):
                    data = gzip.decompress(data)
                break
        if data is None:
            print(f"  ! {name} not found in {src}, skipping", file=sys.stderr)
            return
    else:
        url = BASE + name + ".csv.gz"
        print("  downloading", url)
        req = urllib.request.Request(url, headers={"User-Agent": "HarrylifeBricksManager/1.0"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    data = gzip.decompress(r.read())
                break
            except Exception as e:  # retry flaky downloads
                print("   retry:", e)
                time.sleep(5 * (attempt + 1))
        if data is None:
            raise SystemExit(f"could not download {name}")
    text = io.StringIO(data.decode("utf-8-sig"))
    yield from csv.DictReader(text)


def num(v, default=0):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def strip(url, prefix):
    if not url:
        return ""
    return url[len(prefix):] if url.startswith(prefix) else url


def dump(path, obj):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", help="folder with Rebrickable CSV files (otherwise download)")
    ap.add_argument("--out", default="data")
    a = ap.parse_args()
    out = a.out
    os.makedirs(os.path.join(out, "inv"), exist_ok=True)

    print("themes")
    themes = [[num(r["id"]), r["name"], num(r.get("parent_id"), None)] for r in rows(a.src, "themes")]

    print("colors")
    colors = [[num(r["id"]), r["name"], r.get("rgb", "888888"),
               1 if str(r.get("is_trans", "")).strip().lower() in ("t", "true", "1") else 0]
              for r in rows(a.src, "colors")]

    print("part categories")
    pcats = [[num(r["id"]), r["name"]] for r in rows(a.src, "part_categories")]

    print("sets")
    sets = []
    set_nums = set()
    for r in rows(a.src, "sets"):
        sets.append([r["set_num"], r["name"], num(r.get("year")), num(r.get("theme_id")),
                     num(r.get("num_parts")), strip(r.get("img_url", ""), SET_IMG)])
        set_nums.add(r["set_num"])

    print("minifigs")
    figs = {}
    for r in rows(a.src, "minifigs"):
        figs[r["fig_num"]] = [r["fig_num"], r["name"], num(r.get("num_parts")),
                              strip(r.get("img_url", ""), SET_IMG), []]

    print("inventories")
    # keep only the newest inventory version of each set / minifig
    best = {}
    for r in rows(a.src, "inventories"):
        sn, v, iid = r["set_num"], num(r.get("version"), 1), num(r["id"])
        if sn not in best or v > best[sn][0]:
            best[sn] = (v, iid)
    inv_owner = {iid: sn for sn, (v, iid) in best.items()}

    shards = [dict() for _ in range(SHARDS)]

    def entry(sn):
        d = shards[shard_of(sn)]
        if sn not in d:
            d[sn] = {"p": [], "m": [], "s": []}
        return d[sn]

    print("inventory parts (largest table, takes a minute)")
    combos = {}  # (part, color) -> image path
    for r in rows(a.src, "inventory_parts"):
        part, color = r["part_num"], num(r["color_id"])
        key = (part, color)
        img = r.get("img_url", "")
        if key not in combos or (not combos[key] and img):
            combos[key] = strip(img, PART_IMG)
        owner = inv_owner.get(num(r["inventory_id"]))
        if owner:
            spare = 1 if str(r.get("is_spare", "")).strip().lower() in ("t", "true", "1") else 0
            entry(owner)["p"].append([part, color, num(r.get("quantity"), 1), spare])

    print("inventory minifigs")
    for r in rows(a.src, "inventory_minifigs"):
        owner = inv_owner.get(num(r["inventory_id"]))
        if not owner:
            continue
        fig = r["fig_num"]
        entry(owner)["m"].append([fig, num(r.get("quantity"), 1)])
        if fig in figs and owner in set_nums and owner not in figs[fig][4]:
            figs[fig][4].append(owner)

    print("inventory sets")
    for r in rows(a.src, "inventory_sets"):
        owner = inv_owner.get(num(r["inventory_id"]))
        if owner:
            entry(owner)["s"].append([r["set_num"], num(r.get("quantity"), 1)])

    print("parts")
    by_part = defaultdict(list)
    for (p, c), img in combos.items():
        by_part[p].append([c, img])
    parts = []
    for r in rows(a.src, "parts"):
        p = r["part_num"]
        cl = sorted(by_part.get(p, []), key=lambda x: x[0])
        parts.append([p, r["name"], num(r.get("part_cat_id")), cl])

    print("writing JSON")
    dump(os.path.join(out, "themes.json"), themes)
    dump(os.path.join(out, "colors.json"), colors)
    dump(os.path.join(out, "partcats.json"), pcats)
    dump(os.path.join(out, "sets.json"), sets)
    dump(os.path.join(out, "minifigs.json"), list(figs.values()))
    dump(os.path.join(out, "parts.json"), parts)
    for i, d in enumerate(shards):
        dump(os.path.join(out, "inv", f"{i}.json"), d)
    meta = {
        "built": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
        "sets": len(sets), "minifigs": len(figs), "parts": len(parts),
        "partColors": len(combos), "colors": len(colors), "themes": len(themes),
        "shards": SHARDS,
    }
    dump(os.path.join(out, "meta.json"), meta)
    print("done:", meta)


if __name__ == "__main__":
    main()
