"""One-time migration: Webflow CMS blog export -> committed Astro content (src/content/blog/*.md).

Reads (gitignored, local only):
  client-docs/webflow/blogs.json      Webflow CMS export, 180 items (120 live, 60 drafts)
  client-docs/live/asset-map.json     local public path -> Webflow CDN url (from the page port)
  client-docs/live/pages/blog/<slug>.html   saved live page (only for the date the live site prints)
  src/ported/pages/blog/<slug>.html   ported live markup (only for --check)
Writes (committed):
  src/content/blog/<slug>.md          one file per CMS item; body = the CMS post-body (HTML)
  src/content/blog-categories/<slug>.md
Usage (repo root): python -I scripts/migrate-blog-content.py [--check]
--check compares each generated body with the ported live content block and prints mismatches.
"""
import html as htmlmod, json, os, re, sys, glob
from datetime import datetime, timezone
from urllib.parse import unquote

sys.stdout.reconfigure(encoding="utf-8")
from bs4 import BeautifulSoup
from PIL import Image

CHECK = "--check" in sys.argv
CDN_TO_LOCAL = {}
for path, url in json.load(open("client-docs/live/asset-map.json", encoding="utf-8")).items():
    name = path.replace("public", "", 1)  # public/images/site/x.jpg -> /images/site/x.jpg
    CDN_TO_LOCAL[url] = name
    CDN_TO_LOCAL[unquote(url)] = name
    CDN_TO_LOCAL[url.replace("%20", " ")] = name
    CDN_TO_LOCAL[htmlmod.unescape(url)] = name

# Links the client's copy points at that are dead on the live site -> nearest live page (see client-docs/PROGRESS.md).
LINK_RETARGET = {
    "/faq": "/contact-us",
    "/general-information-request#GIR-Hours": "/contact-us#office-hours",
    "/general-information-request": "/contact-us",
    "/services/cryosurgery": "/services/surgery",
    "/services/vet-ultrasounds-near-me": "/services/digital-radiology-near-me",
    "/services/heartworm-testing": "/services/pet-diagnostic-lab-near-me",
    "/services/bathing": "/services",
    "/services/pet-dental-cleanings-near-me": "/services/dentistry",
    "/appointment-request": "/request-an-appointment",
    "/contact-us-draft": "/contact-us",
}
CDN_RE = re.compile(r'https://(?:cdn\.prod\.website-files\.com|uploads-ssl\.webflow\.com|assets-global\.website-files\.com)/[^\s"\'<>,)]+')
SITE = "https://www.switzerlandanimalhospital.com"


def local_name_for(url: str) -> str | None:
    """Local public path for a Webflow CDN image: the asset map, else the port's own naming rule."""
    hit = CDN_TO_LOCAL.get(url) or CDN_TO_LOCAL.get(htmlmod.unescape(url)) or CDN_TO_LOCAL.get(unquote(url))
    if hit:
        return hit
    base = unquote(url.split("/")[-1].split("?")[0])
    clean = re.sub(r"^[0-9a-f]{24}_", "", base)
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", clean).strip("-").lower() or "file"
    if os.path.exists(f"public/images/site/{clean}"):
        return f"/images/site/{clean}"
    return None


def normalise_rich_text(body: str) -> str:
    """Webflow's rendered rich text: figure classes, list roles, image attributes, local image paths."""
    soup = BeautifulSoup(body, "html.parser")
    for fig in soup.find_all("figure"):
        classes = fig.get("class", [])
        align = [c for c in classes if c.startswith("w-richtext-align-")]
        fig.attrs = {}
        fig["class"] = align + ["w-richtext-figure-type-image"] if "w-richtext-figure-type-image" in classes else classes
    for a in soup.find_all(attrs={"data-rt-align": True}):
        del a["data-rt-align"]
    for lst in soup.find_all(["ol", "ul"]):
        lst["role"] = "list"
    for a in soup.find_all("a"):
        if not a.has_attr("href"):
            a["href"] = "#"
    for img in soup.find_all("img"):
        if img.get("loading") == "auto":
            img["loading"] = "lazy"
        for attr in ("height", "width"):
            if img.get(attr) == "auto":
                del img[attr]
        src = img.get("src", "")
        if src.startswith("http"):
            local = local_name_for(src)
            if local:
                img["src"] = local
    return re.sub(r">\s*\n\s*<", "><", str(soup))  # Webflow renders rich text without the source newlines


def localise_body(body: str) -> str:
    def sub(m):
        u = m.group(0)
        return CDN_TO_LOCAL.get(u) or CDN_TO_LOCAL.get(htmlmod.unescape(u)) or u
    body = CDN_RE.sub(sub, body)
    body = re.sub(r"https?://(?:www\.)?switzerlandanimalhospital\.com\"", "/\"", body)  # bare home link
    body = re.sub(r"https?://(?:www\.)?switzerlandanimalhospital\.com(?=[/#?])", "", body)  # internal links -> relative
    body = re.sub(r'\s+id=""', "", body)  # Webflow's empty rich-text ids are not in the live output
    for old, new in LINK_RETARGET.items():
        body = re.sub(r'(href=")' + re.escape(old) + r'(")', lambda m: m.group(1) + new + m.group(2), body)
    return normalise_rich_text(body)


def yaml_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def live_display_date(slug):
    p = f"client-docs/live/pages/blog/{slug}.html"
    if not os.path.exists(p):
        return None
    m = re.search(r'<div class="post-date"><div>([A-Za-z]+ \d{1,2}, \d{4})</div>', open(p, encoding="utf-8").read())
    return datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat() if m else None


def main():
    data = json.load(open("client-docs/webflow/blogs.json", encoding="utf-8"))
    items = data["items"]
    live_order = [i for i in items if not i["isDraft"]]
    out_dir = "src/content/blog"
    os.makedirs(out_dir, exist_ok=True)
    cat_dir = "src/content/blog-categories"
    os.makedirs(cat_dir, exist_ok=True)
    os.makedirs("src/assets/blog", exist_ok=True)
    if not os.path.exists("src/assets/blog/.gitkeep"):
        open("src/assets/blog/.gitkeep", "w").close()

    for c in json.load(open("client-docs/webflow/blog-categories.json", encoding="utf-8"))["items"]:
        fd = c["fieldData"]
        open(f"{cat_dir}/{fd['slug']}.md", "w", encoding="utf-8", newline="\n").write(
            f"---\nname: {yaml_str(fd['name'])}\n---\n"
        )

    mismatches = []
    for n, item in enumerate(items):
        fd = item["fieldData"]
        slug = fd["slug"]
        live = not item["isDraft"]
        when = live_display_date(slug)
        if not when:
            ts = item.get("lastPublished") or item.get("createdOn")
            when = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc).date().isoformat()
        thumb = fd.get("post-thumbnail") or {}
        thumb_url = thumb.get("url") if isinstance(thumb, dict) else None
        card = CDN_TO_LOCAL.get(thumb_url, "") if thumb_url else ""
        header_srcset = None
        if card:
            base, ext = os.path.splitext(card)
            sizes = [w for w in (500, 800, 1080, 1600) if os.path.exists("public" + f"{base}-p-{w}{ext}")]
            if sizes:
                natural = Image.open("public" + card).size[0]  # the original file is the last candidate, at its own width
                header_srcset = ", ".join(f"{base}-p-{w}{ext} {w}w" for w in sizes) + f", {card} {natural}w"
        body = localise_body(fd.get("post-body") or "")
        fm = [
            "---",
            f"name: {yaml_str(fd['name'])}",
            f"pubDate: {when}",
            f"draft: {'false' if live else 'true'}",
            f"listOrder: {n}",
            f"titleTag: {yaml_str(fd.get('title-tag') or '')}",
            f"metaDescription: {yaml_str(fd.get('meta-description') or '')}",
            f"postSummary: {yaml_str(fd.get('post-summary') or '')}",
            f'displayDate: "{when}"',
        ]
        if card:
            fm.append(f"cardImage: {yaml_str(card)}")
            fm.append(f"headerImage: {yaml_str(card)}")
        if header_srcset:
            fm.append(f"headerSrcset: {yaml_str(header_srcset)}")
        fm.append("---")
        text = "\n".join(fm) + "\n" + body.strip() + "\n"
        open(f"{out_dir}/{slug}.md", "w", encoding="utf-8", newline="\n").write(text)

        if CHECK and live:
            ported = f"src/ported/pages/blog/{slug}.html"
            if not os.path.exists(ported):
                mismatches.append((slug, "no ported page"))
                continue
            want = BeautifulSoup(open(ported, encoding="utf-8").read(), "html.parser").select_one(".content-rt")
            got = BeautifulSoup(f'<div class="content-rt">{body}</div>', "html.parser").select_one(".content-rt")
            if want is None or want.decode_contents().replace(" ", "") != got.decode_contents().replace(" ", ""):
                mismatches.append((slug, "content-rt differs"))
    print(f"wrote {len(items)} posts ({len(live_order)} live)")
    if CHECK:
        print(f"body mismatches vs ported live: {len(mismatches)}")
        for s, why in mismatches[:15]:
            print("  ", s, why)


if __name__ == "__main__":
    main()
