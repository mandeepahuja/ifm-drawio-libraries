"""Splits library entries whose single picture does not match every part number that points at it.

For each entry of one library it groups the parts by their ifm.com picture (picture-map.json, made by survey_pictures.py),
merges pictures that look the same, and then
  - keeps the entry when its picture already matches the website,
  - keeps the old picture and snap point for the group it matches, and
  - makes one new entry (picture from ifm.com, snap point from the old entry's connector side) for every other group.
catalog-index.json is remapped so every part number points at the entry with its own picture.

usage:  python rebuild_by_picture.py "ifm - Position & motion sensors.xml"           dry run: writes _work/, changes nothing
        python rebuild_by_picture.py "ifm - Position & motion sensors.xml" --apply   writes the library and the index
Review _work/sheets/*.png before using --apply: a red ring is the snap point, REVIEW means the point was copied, not measured.
needs:  Pillow, numpy, curl, the drawio-ifm-library skill scripts (drawio_lib.py)
"""
import argparse
import base64
import collections
import io
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

REPO = Path(__file__).resolve().parents[2]
WORK = Path(__file__).with_name("_work")
SKILL = Path.home() / ".copilot" / "skills" / "drawio-ifm-library" / "scripts"
sys.path.insert(0, str(SKILL))
import drawio_lib as d  # noqa: E402

SAME = 12.0        # pictures closer than this (mean RGB difference of a 16x32 thumbnail) look the same
OLD_SAME = 14.0    # the old 320 px quantized picture against the website picture
ASPECT = 0.12      # and their width/height may differ by at most this (log ratio)


# ---------------------------------------------------------------- picture comparison
def feature(img):
    # some pictures come with a white background instead of transparency: strip it the way the library entries are made
    img = d.strip_white_bg_if_opaque(img.convert("RGBA"))
    a = np.array(img)[:, :, 3]
    ys, xs = np.where(a > 20)
    img = img.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    w, h = img.size
    bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
    bg.alpha_composite(img)
    small = bg.convert("RGB").resize((16, 32) if h >= w else (32, 16), Image.BILINEAR)
    return w / h, np.array(small, dtype=float)


def distance(fa, fb):
    if fa[1].shape != fb[1].shape or abs(np.log(fa[0] / fb[0])) > ASPECT:
        return 999.0
    return float(np.abs(fa[1] - fb[1]).mean())


def fetch_images(first_sku):
    """first_sku: {picture id: a part number that uses it}. Downloads the transparent PNG of each (cached)."""
    folder = WORK / "imgs"
    folder.mkdir(parents=True, exist_ok=True)
    cfg = []
    for uid, sku in first_sku.items():
        out = folder / f"{uid}.png"
        if not out.exists() or out.stat().st_size < 500:
            cfg.append(f'url = "https://media.ifm.com/dam/{uid}/original,f_png,w_576,h_576/{sku}.png"\noutput = "{out.as_posix()}"\n')
    if cfg:
        (WORK / "curl.cfg").write_text("".join(cfg))
        subprocess.run(["curl.exe", "-s", "-L", "--parallel", "--parallel-max", "8", "-K", str(WORK / "curl.cfg")], check=True)
    return {uid: folder / f"{uid}.png" for uid in first_sku}


# ---------------------------------------------------------------- snap points
def side_of(x, y):
    gap = {"bottom": 1 - y, "top": y, "left": x, "right": 1 - x}
    s = min(gap, key=gap.get)
    return s if gap[s] < 0.12 else None


def find_stub(sub, prefer):
    """The M12 connector or cable end is a narrow stub that sticks out of the body: the silhouette is narrow close to one edge
    and has widened to the body's width a little further in. Returns (side, position along the edge) or None."""
    H, W = sub.shape
    best = None
    for side in ("bottom", "top", "left", "right"):
        vert = side in ("bottom", "top")
        length, span = (H, W) if vert else (W, H)
        prof = []
        for t in range(int(length * 0.35)):
            line = sub[H - 1 - t, :] if side == "bottom" else sub[t, :] if side == "top" else sub[:, t] if side == "left" else sub[:, W - 1 - t]
            prof.append(np.where(line)[0])
        if not prof:
            continue
        widths = [len(p) / span for p in prof]
        if widths[-1] < 0.6 or max(widths) < 0.6:
            continue
        probe = [k for k in range(int(length * 0.03), int(length * 0.12) + 1) if k < len(widths)]
        if not probe:
            continue
        k = min(probe, key=lambda j: widths[j])
        # on a long picture the connector is at one end; a narrow thing on a long side is a nut or a collar, unless it is really slim
        lengthwise = (H >= 1.3 * W and vert) or (W >= 1.3 * H and not vert) or (H < 1.3 * W and W < 1.3 * H)
        limit = 0.35 if lengthwise else 0.22
        mid = float(prof[k].mean()) / span if len(prof[k]) else 0.0
        if not lengthwise and abs(mid - 0.5) > 0.15:
            continue     # a nut or collar off to one side, not the connector
        if 0 < widths[k] <= limit and (not best or widths[k] < best[0]):
            cand = (widths[k], side, float(prof[k].mean()))
            if prefer == side and best and cand[0] <= best[0] * 1.5 + 0.05:
                best = cand
            elif not best or cand[0] < best[0] * (1.5 if best[1] == prefer else 1.0):
                best = cand
    return (best[1], best[2]) if best else None


def connector_point(img, prefer, old_pts=None, old_aspect=None):
    """Finds where the cable plugs into the main product of a picture.

    First looks for a narrow stub sticking out of the body (find_stub). When there is none the connector is hidden in the picture
    (the usual case for a flow meter whose M12 socket is behind the housing), so the old entry's point is kept. When the stub
    search fails on a slim product, the narrowest end of the long axis is used. Returns (point or None, note); a note starting
    with REVIEW means look at this one.
    """
    a = np.array(img.convert("RGBA"))[:, :, 3] > 40
    lab, n = ndimage.label(a)
    if not n:
        return None, "REVIEW: empty picture"
    sizes = ndimage.sum(a, lab, range(1, n + 1))
    order = np.argsort(sizes)[::-1]
    main = lab == (order[0] + 1)
    notes = []
    if n > 1 and sizes[order[1]] > 0.2 * sizes[order[0]]:
        notes.append("several objects")
    h, w = main.shape
    ys, xs = np.where(main)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sub = main[y0:y1, x0:x1]
    H, W = sub.shape
    stub = find_stub(sub, prefer)
    if stub:
        best, along = stub
        if prefer and best != prefer:
            notes.append("side changed")
        if best == "bottom":
            pt = ((x0 + along) / w, (y1 - 0.02 * H) / h)
        elif best == "top":
            pt = ((x0 + along) / w, (y0 + 0.02 * H) / h)
        elif best == "left":
            pt = ((x0 + 0.02 * W) / w, (y0 + along) / h)
        else:
            pt = ((x1 - 0.02 * W) / w, (y0 + along) / h)
        return pt, ("REVIEW: " + ", ".join(notes)) if notes else ""
    # no stub: the connector is hidden behind the housing. When the picture has the same layout as the old one (similar
    # proportions) its point is the best guess; otherwise use the top centre of the body, where the display or the cap is.
    if old_pts and old_aspect and abs(np.log((W / H) / old_aspect)) < 0.15:
        return None, "REVIEW: no stub, old point kept"
    top = np.where(sub[: max(3, int(H * 0.03)), :].any(axis=0))[0]
    notes.append("no stub: top centre")
    return (((x0 + float(top.mean())) / w, (y0 + 0.02 * H) / h), "REVIEW: " + ", ".join(notes)) if len(top) else (None, "REVIEW: no stub, old point kept")


def edge_point(img, side):
    """Centre of the picture's silhouette along one edge (used when a family rule says where its connector is)."""
    a = np.array(img.convert("RGBA"))[:, :, 3] > 40
    lab, n = ndimage.label(a)
    sizes = ndimage.sum(a, lab, range(1, n + 1))
    main = lab == (int(np.argmax(sizes)) + 1)
    h, w = main.shape
    ys, xs = np.where(main)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sub = main[y0:y1, x0:x1]
    H, W = sub.shape
    band = sub[: max(3, int(H * 0.03)), :] if side == "top" else sub[H - max(3, int(H * 0.03)):, :]
    cols = np.where(band.any(axis=0))[0]
    cx = x0 + (float(cols.mean()) if len(cols) else W / 2)
    return (cx / w, (y0 + 0.02 * H) / h if side == "top" else (y1 - 0.02 * H) / h)


def connector_point_ends(img, prefer):
    """Older method: the narrowest end of the long axis (kept for slim products; not used when a stub is found)."""
    a = np.array(img.convert("RGBA"))[:, :, 3] > 40
    lab, n = ndimage.label(a)
    sizes = ndimage.sum(a, lab, range(1, n + 1))
    main = lab == (int(np.argmax(sizes)) + 1)
    notes = []
    h, w = main.shape
    ys, xs = np.where(main)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    sub = main[y0:y1, x0:x1]
    H, W = sub.shape
    nv, nh = max(3, int(H * 0.04)), max(3, int(W * 0.04))
    bands = {"bottom": sub[H - nv:, :], "top": sub[:nv, :], "left": sub[:, :nh], "right": sub[:, W - nh:]}
    span = {"bottom": W, "top": W, "left": H, "right": H}
    narrow = {s: float((bands[s].any(axis=0) if s in ("bottom", "top") else bands[s].any(axis=1)).sum()) / span[s] for s in bands}
    best = min(narrow, key=narrow.get)
    # a long picture has its connector at one end of the long axis (the sides only show what sticks out, such as a nut)
    cand = ["bottom", "top"] if H >= 1.3 * W else ["left", "right"] if W >= 1.3 * H else list(narrow)
    best = min(cand, key=narrow.get)
    if prefer in cand and narrow[prefer] <= narrow[best] * 1.6 + 0.05:
        best = prefer
    if narrow[best] > (0.8 if len(cand) == 2 else 0.5):
        return None, "REVIEW: no narrow end"
    if prefer and best != prefer:
        notes.append("side changed")
    run = np.where(bands[best].any(axis=0) if best in ("bottom", "top") else bands[best].any(axis=1))[0]
    along = float(run.mean())
    if best == "bottom":
        pt = ((x0 + along) / w, (y1 - 0.02 * H) / h)
    elif best == "top":
        pt = ((x0 + along) / w, (y0 + 0.02 * H) / h)
    elif best == "left":
        pt = ((x0 + 0.02 * W) / w, (y0 + along) / h)
    else:
        pt = ((x1 - 0.02 * W) / w, (y0 + along) / h)
    return pt, ("REVIEW: " + ", ".join(notes)) if notes else ""


# ---------------------------------------------------------------- entries
def entry_xml_png(entry):
    xml = entry["xml"]
    if "<mxGraphModel" not in xml[:20]:
        xml = d.decode_mx_xml(xml)
    return base64.b64decode(re.search(r"image=data:image/png,([A-Za-z0-9+/=]+)", xml).group(1))


def make_entry(png_bytes, size, title, label, points, canvas_max, tags):
    cw, ch = d.canvas_dims(size, canvas_max)
    style = ("shape=image;verticalLabelPosition=bottom;verticalAlign=top;labelBackgroundColor=none;imageAspect=0;aspect=fixed;html=1;"
             f"image=data:image/png,{base64.b64encode(png_bytes).decode('ascii')};")
    if points:
        style += "points=[" + ",".join(f"[{x:.3f},{y:.3f},0]" for x, y in points) + "];"
    xml = ('<mxGraphModel><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
           f'<mxCell id="2" value="{label}" style="{style}" vertex="1" parent="1">'
           f'<mxGeometry x="0" y="0" width="{cw}" height="{ch}" as="geometry"/></mxCell></root></mxGraphModel>')
    return {"xml": xml, "w": cw, "h": ch, "title": title, "aspect": "fixed", "tags": tags}


def encode_png(img, colors):
    """8-bit indexed PNG. 240 px and 128 colours look the same at the 100 px the shapes are drawn at, and are about 40% smaller."""
    q = img.convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.FLOYDSTEINBERG)
    buf = io.BytesIO()
    q.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def shrink_entry(entry, png_max, colors, canvas_max):
    """Re-encodes a picture that is larger than png_max; title, label, tags and snap points stay as they are."""
    img = Image.open(io.BytesIO(entry_xml_png(entry))).convert("RGBA")
    if max(img.size) <= png_max:
        return entry
    s = png_max / max(img.size)
    img = img.resize((max(1, round(img.width * s)), max(1, round(img.height * s))), Image.LANCZOS)
    xml = entry["xml"] if "<mxGraphModel" in entry["xml"][:20] else d.decode_mx_xml(entry["xml"])
    label = re.search(r'<mxCell id="2" value="([^"]*)"', xml).group(1)
    out = make_entry(encode_png(img, colors), img.size, entry["title"], label, d._entry_png_and_points(entry)[1], canvas_max, entry.get("tags", ""))
    return out


def family_name(title):
    rest = title.split(" - ", 1)[1] if " - " in title else title
    return re.sub(r"\s*\(\d+ models?\)\s*$", "", rest).strip()


def cluster_title(skus, desc):
    skus = sorted(skus)
    return f"{skus[0]} - {desc}" if len(skus) == 1 else f"{skus[0]} +{len(skus) - 1} similar - {desc}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("library")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--png-max", type=int, default=240, help="longest side of the stored pictures in px (default 240)")
    ap.add_argument("--colors", type=int, default=128, help="palette size of the stored pictures (default 128)")
    args = ap.parse_args()
    WORK.mkdir(exist_ok=True)
    idx = json.loads((REPO / "catalog-index.json").read_text(encoding="utf-8"))
    pmap = json.loads((Path(__file__).with_name("picture-map.json")).read_text(encoding="utf-8"))["p"]
    # snap points checked by eye, keyed by the first part number of the entry: they win over the measured ones
    ov_path = Path(__file__).with_name("points-overrides.json")
    rp = Path(__file__).with_name("points-rules.json")
    rules = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else {}
    overrides = {k: [tuple(p) for p in v] for k, v in json.loads(ov_path.read_text(encoding="utf-8")).items()} if ov_path.exists() else {}
    L = idx["libs"].index(args.library)
    path = REPO / args.library
    old = d.load_library(str(path))
    canvas_max, _ = d.preset_for(args.library)
    png_max = args.png_max
    by_entry = collections.defaultdict(list)
    for s, (l, i) in idx["skus"].items():
        if l == L:
            by_entry[i].append(s)

    has_pic = lambda s: s in pmap and pmap[s].count("-") >= 4
    first = {}
    for ss in by_entry.values():
        for s in sorted(ss):
            if has_pic(s):
                first.setdefault(pmap[s], s)
    paths = fetch_images(first)
    feats = {u: feature(Image.open(p)) for u, p in paths.items()}

    new_items, remap, report, changed = [], {}, [], []
    for i, entry in enumerate(old):
        skus = sorted(by_entry.get(i, []))
        withpic = [s for s in skus if has_pic(s)]
        nopic = [s for s in skus if not has_pic(s)]
        counts = collections.Counter(pmap[s] for s in withpic)
        order = sorted(counts, key=lambda u: (-counts[u], u))
        clusters = []   # each: {"rep": picture id, "uuids": [...], "skus": [...]}
        for u in order:
            for c in clusters:
                if distance(feats[c["rep"]], feats[u]) < SAME:
                    c["uuids"].append(u)
                    break
            else:
                clusters.append({"rep": u, "uuids": [u], "skus": []})
        for s in withpic:
            for c in clusters:
                if pmap[s] in c["uuids"]:
                    c["skus"].append(s)
        old_img = Image.open(io.BytesIO(entry_xml_png(entry))).convert("RGBA")
        old_feat, old_pts = feature(old_img), d._entry_png_and_points(entry)[1]
        # which group keeps the old picture: the closest one under the threshold
        scores = [distance(old_feat, feats[c["rep"]]) for c in clusters]
        keep = min(range(len(clusters)), key=lambda k: scores[k]) if clusters and min(scores) < OLD_SAME else None
        if not clusters:
            new_items.append(entry)
            remap.update({s: len(new_items) - 1 for s in skus})
            report.append((i, entry["title"], len(skus), 0, "no website pictures: unchanged"))
            continue
        if len(clusters) == 1 and keep == 0:
            new_items.append(entry)
            remap.update({s: len(new_items) - 1 for s in skus})
            report.append((i, entry["title"], len(skus), 1, "ok: picture matches"))
            continue
        desc = family_name(entry["title"])
        biggest = max(range(len(clusters)), key=lambda k: len(clusters[k]["skus"]))
        clusters[biggest]["skus"] += nopic      # parts ifm.com does not list (or family codes) go with the biggest group
        for k in sorted(range(len(clusters)), key=lambda k: -len(clusters[k]["skus"])):
            c = clusters[k]
            title = cluster_title([s for s in c["skus"] if not s.endswith("X")] or c["skus"], desc)
            tags = " ".join(sorted(c["skus"]))
            label = sorted(c["skus"])[0]
            if k == keep:
                e = make_entry(entry_xml_png(entry), old_img.size, title, label, old_pts, canvas_max, tags)
                flag = "kept picture"
            else:
                img = d.crop_and_resize(d.strip_white_bg_if_opaque(Image.open(paths[c["rep"]]).convert("RGBA")), png_max)
                rule = next((rules[k] for k in sorted(rules, key=len, reverse=True) if label.startswith(k)), "auto")
                if rule in ("top", "bottom") and len(old_pts) == 1:
                    pts, note = [edge_point(img, rule)], ""
                elif rule == "old" and old_pts:
                    pts, note = old_pts, "old point"
                elif len(old_pts) == 1:
                    pt, note = connector_point(img, side_of(*old_pts[0]), old_pts, old_feat[0])
                    pts = [pt] if pt else old_pts
                else:
                    pts, note = old_pts, "REVIEW: copied points"
                pts = overrides.get(label, pts)
                if label in overrides:
                    note = "override"
                e = make_entry(encode_png(img, args.colors), img.size, title, label, pts, canvas_max, tags)
                flag = "NEW" + (f" {note}" if note else "")
            new_items.append(e)
            remap.update({s: len(new_items) - 1 for s in c["skus"]})
            changed.append((len(new_items) - 1, e, flag, len(c["skus"])))
        report.append((i, entry["title"], len(skus), len(clusters), f"split into {len(clusters)}" + (f" (old picture kept for group {keep + 1})" if keep is not None else " (old picture matched none)")))

    before = sum(len(entry_xml_png(e)) for e in new_items)
    new_items = [shrink_entry(e, png_max, args.colors, canvas_max) for e in new_items]
    changed = [(pos, new_items[pos], flag, count) for pos, e, flag, count in changed]
    print(f"pictures {before // 1024} KB -> {sum(len(entry_xml_png(e)) for e in new_items) // 1024} KB")
    print(f"{len(old)} old entries -> {len(new_items)} new entries; {len(changed)} entries rebuilt")
    for r in report:
        if not r[4].startswith("ok"):
            print(f"  {r[0]:3d} {r[1][:52]:52s} {r[2]:3d} parts  {r[4]}")

    # contact sheets of every rebuilt entry
    sheets = WORK / "sheets"
    sheets.mkdir(exist_ok=True)
    for f in sheets.glob("*.png"):
        f.unlink()
    tiles = []
    for n, (pos, e, flag, count) in enumerate(changed):
        img, pts = d._entry_png_and_points(e)
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))
        bg.alpha_composite(img)
        s = min(230 / bg.width, 200 / bg.height)
        v = bg.convert("RGB").resize((max(1, int(bg.width * s)), max(1, int(bg.height * s))), Image.LANCZOS)
        dr = ImageDraw.Draw(v)
        for x, y in pts:
            cx, cy = x * v.width, y * v.height
            dr.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), outline=(255, 0, 0), width=2)
        t = Image.new("RGB", (250, 250), (255, 255, 255))
        t.paste(v, ((250 - v.width) // 2, 24))
        dd = ImageDraw.Draw(t)
        dd.text((4, 3), e["title"][:40], fill=(0, 0, 0))
        dd.text((4, 14), f"{count} parts  {flag}", fill=(200, 0, 0) if "REVIEW" in flag else (80, 80, 80))
        tiles.append(t)
    for k in range(0, len(tiles), 20):
        grp = tiles[k:k + 20]
        sh = Image.new("RGB", (250 * 5, 250 * ((len(grp) + 4) // 5)), (255, 255, 255))
        for j, t in enumerate(grp):
            sh.paste(t, ((j % 5) * 250, (j // 5) * 250))
        sh.save(sheets / f"sheet_{k // 20}.png")
    print(f"{len(tiles)} tiles in {len(list(sheets.glob('*.png')))} sheet(s): {sheets}")
    for pos, e, flag, count in changed:
        if "REVIEW" in flag:
            print(f"  {flag:45s} {e['title'][:60]}")

    # remap the index
    new_idx = json.loads(json.dumps(idx))
    for s in list(new_idx["skus"]):
        if new_idx["skus"][s][0] == L:
            new_idx["skus"][s] = [L, remap[s]]
    for key in [k for k in new_idx["t"] if k.startswith(f"{L},")]:
        del new_idx["t"][key]
    for n, e in enumerate(new_items):
        img, pts = d._entry_png_and_points(e)
        new_idx["t"][f"{L},{n}"] = [e["title"], len(pts) or 1]
    unmapped = [s for s, v in idx["skus"].items() if v[0] == L and s not in remap]
    assert not unmapped, unmapped
    (WORK / "library.new.xml").write_text("", encoding="utf-8")
    d.save_library(str(WORK / "library.new.xml"), new_items)
    (WORK / "catalog-index.new.json").write_text(json.dumps(new_idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    if args.apply:
        d.save_library(str(path), new_items)
        (REPO / "catalog-index.json").write_text(json.dumps(new_idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print("applied: library and catalog-index.json written")
    else:
        print("dry run: nothing changed in the repo. Review the sheets, then run again with --apply")


if __name__ == "__main__":
    main()
