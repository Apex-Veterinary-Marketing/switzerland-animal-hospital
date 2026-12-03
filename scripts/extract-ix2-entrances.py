"""Scroll-entrance table from the live Webflow IX2 data.

Reads client-docs/live/ix2.json (saved from the live site's shared IX2 bundle) and writes
src/data/ix2-entrances.json: for each element id (the Webflow data-w-id), the scroll-into-view
entrances that run on it, one per breakpoint list, in event order.

Only SCROLL_INTO_VIEW events with effectIn set are kept (entrances). The presets used on live are
slideInBottom, slideInLeft, slideInRight and shrinkIn; anything else is reported and skipped.

Usage: python -I scripts/extract-ix2-entrances.py
"""
import collections, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "client-docs", "live", "ix2.json")
OUT = os.path.join(ROOT, "src", "data", "ix2-entrances.json")
PRESETS = {"slideInBottom": "bottom", "slideInLeft": "left", "slideInRight": "right", "shrinkIn": "shrink"}

with open(SRC, encoding="utf-8") as f:
    data = json.load(f)

out = collections.OrderedDict()
skipped = collections.Counter()
for event_id, ev in data["events"].items():
    if ev.get("eventTypeId") != "SCROLL_INTO_VIEW" or not ev.get("config", {}).get("effectIn"):
        continue
    action = ev.get("action", {})
    preset = action.get("config", {}).get("actionListId")
    if preset not in PRESETS:
        skipped[preset or action.get("actionTypeId")] += 1
        continue
    cfg = ev["config"]
    entry = {
        "media": ev.get("mediaQueries", []),
        "preset": PRESETS[preset],
        "delay": int(cfg.get("delay", 0)),
        "offset": cfg.get("scrollOffsetValue", 0),
        "event": event_id,
    }
    targets = ev.get("targets") or [ev.get("target") or {}]
    for t in targets:
        wid = (t.get("id") or "").split("|")[-1]
        if wid:
            out.setdefault(wid, []).append(entry)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, indent=1)
    f.write("\n")
print(f"{sum(len(v) for v in out.values())} entrances on {len(out)} elements -> {OUT}")
if skipped:
    print("skipped presets:", dict(skipped), file=sys.stderr)
