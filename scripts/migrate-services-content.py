"""One-time migration: Webflow CMS services export -> committed Astro content.

Reads (gitignored, local only):
  client-docs/webflow/services.json              39 CMS items
  client-docs/webflow/services-categories.json   3 categories
  client-docs/live/asset-map.json                local public path -> Webflow CDN url (via migrate-blog-content.py)
  client-docs/live/pages/services/<slug>.html    saved live pages (the live set, and --check)
Writes (committed):
  src/content/services/<slug>.md                 one file per CMS item (frontmatter only; the rich text lives in contentBlocks/faqs)
  src/content/service-categories/<slug>.md       one file per category

Rules (every one is also described in client-docs/PROGRESS.md):
  - Live set = the 16 saved live service pages. draft is false for them and true for the other CMS items.
    pet-vaccinations-near-me is a CMS draft but live, so it is written with draft: false.
  - contentBlocks: slots 1..4 of the CMS (content-block-N + content-image-N). A slot with a body and/or an image
    becomes one entry (empty body = image only). style "cta" = the closing booking block (embed button).
  - The live order (the live index and category pages) is written as `order`. The CMS export has no order field.
  - showOnServicesIndex is false for the four live services the live /services index does not list. The CMS export has
    no field for that membership, so it is recorded here.
  - Links are rewritten exactly as in the blog migration (migrate-blog-content.py: LINK_RETARGET, absolute to relative,
    CDN to local). The embed divs of Webflow rich text render as <div class="w-embed"> on the live site.

Usage (repo root): python -I scripts/migrate-services-content.py [--check]
--check compares each live page's block counts with the committed entries.
"""
import importlib.util, json, os, re, sys

sys.stdout.reconfigure(encoding="utf-8")
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("blog_migrate", os.path.join(HERE, "migrate-blog-content.py"))
blog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(blog)  # shared helpers: asset map, rich-text normalisation, LINK_RETARGET

CHECK = "--check" in sys.argv

# Live order: the live /services index and the three category pages list the services in this order.
LIVE_ORDER = [
    "dentistry", "digital-radiology-near-me", "emergency-care", "amputation", "cancer-surgery", "ear-surgery",
    "internal-surgery", "laser-surgery", "k-laser-therapy", "ligature", "microchipping-near-me",
    "pet-diagnostic-lab-near-me", "pet-vaccinations-near-me", "spay-neuter-near-me", "surgery", "pet-examinations-near-me",
]
# Live services the live /services index does not list (the export has no field for this).
NOT_ON_INDEX = {"amputation", "cancer-surgery", "ear-surgery", "internal-surgery"}
# CMS draft, but live on the site: it gets a page.
LIVE_DESPITE_DRAFT = {"pet-vaccinations-near-me"}
# The live header photo and the mobile hero decoration of the category pages (shared by all list pages).
LIST_HEADER_URL = "https://cdn.prod.website-files.com/689b5a7cac7a13a2eb0bbc13/6995dfd9eb95426a1ab2298b_IMG_5573OP2.jpg"
LIST_HERO_URL = "https://cdn.prod.website-files.com/689b5a7cac7a13a2eb0bbc13/689b5a7cac7a13a2eb0bbc3e_template-hero-image.svg"

LIVE_DIR = "client-docs/live/pages/services"
OUT_SERVICES = "src/content/services"
OUT_CATEGORIES = "src/content/service-categories"


def ys(v):
    """A YAML double-quoted scalar (JSON string escapes are valid YAML), or a bool/number as YAML."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(v, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def rich(body: str) -> str:
    """Blog link/asset rules, then the Webflow embed wrapper the live page prints."""
    out = blog.localise_body(body or "")
    return out.replace('<div data-rt-embed-type="true">', '<div class="w-embed">')


def local_or_cdn(url: str, warn: bool = True) -> str:
    local = blog.local_name_for(url)
    if not local:
        if warn:
            print("WARNING no local file for", url)
        return url
    return local


def count_retargets(raw_strings):
    counts = {}
    for old in blog.LINK_RETARGET:
        n = 0
        for raw in raw_strings:
            n += raw.count(f'href="{old}"') + raw.count(f'href="https://www.switzerlandanimalhospital.com{old}"')
            n += raw.count(f'href="https://switzerlandanimalhospital.com{old}"')
        if n:
            counts[old] = n
    return counts


def main():
    items = json.load(open("client-docs/webflow/services.json", encoding="utf-8"))["items"]
    cats = json.load(open("client-docs/webflow/services-categories.json", encoding="utf-8"))["items"]
    cat_slug = {c["id"]: c["fieldData"]["slug"] for c in cats}

    live_files = {os.path.basename(p)[:-5] for p in os.listdir(LIVE_DIR) if p.endswith(".html")}
    live_set = set(LIVE_ORDER)
    assert live_set == live_files, f"live set differs from the saved live pages: {live_set ^ live_files}"
    non_draft = {i["fieldData"]["slug"] for i in items if not i["isDraft"]}
    assert non_draft | LIVE_DESPITE_DRAFT == live_set, "live set differs from the CMS non-draft items"

    os.makedirs(OUT_SERVICES, exist_ok=True)
    os.makedirs(OUT_CATEGORIES, exist_ok=True)

    raw_all = []
    for c in cats:
        fd = c["fieldData"]
        open(f"{OUT_CATEGORIES}/{fd['slug']}.md", "w", encoding="utf-8", newline="\n").write(
            f"---\nname: {ys(fd['name'])}\n---\n"
        )

    entries = {}
    for item in items:
        fd = item["fieldData"]
        slug = fd["slug"]
        live = slug in live_set
        draft = not live
        raw_all += [v for k, v in fd.items() if isinstance(v, str) and k.startswith(("content-block", "faq-"))]

        # All four CMS slots are kept, in order. Which slots the live page prints empty is a renderer rule
        # (src/lib/service-render.ts): text slots 1-2 and image slots 1-3 always exist on the live page.
        blocks = []
        for n in range(1, 5):
            raw_body = fd.get(f"content-block-{n}") or ""
            img = fd.get(f"content-image-{n}")
            body = rich(raw_body) if raw_body else ""
            cta = bool(raw_body) and "button-color-outline" in raw_body
            entry = {"body": body, "style": "cta" if cta else "default"}
            if img:
                entry["imageSrc"] = local_or_cdn(img["url"], warn=live)
            blocks.append(entry)

        faqs = []
        for n in range(1, 6):
            q, a = fd.get(f"faq-q{n}"), fd.get(f"faq-a{n}")
            if q and a:
                faqs.append({"question": q, "answer": rich(a)})

        service_cats = [cat_slug[c] for c in (fd.get("service-category") or [])]
        lines = ["---", f"name: {ys(fd['name'])}"]
        if fd.get("custom-name"):
            lines.append(f"customName: {ys(fd['custom-name'])}")
        lines.append(f"draft: {ys(draft)}")
        if live:
            lines.append(f"order: {LIVE_ORDER.index(slug)}")
            lines.append(f"showOnServicesIndex: {ys(slug not in NOT_ON_INDEX)}")
        if fd.get("service-icon"):
            lines.append(f"serviceIconSrc: {ys(local_or_cdn(fd['service-icon']['url'], warn=live))}")
        if fd.get("page-header-image"):
            lines.append(f"pageHeaderSrc: {ys(local_or_cdn(fd['page-header-image']['url'], warn=live))}")
        lines.append("serviceCategory: [" + ", ".join(ys(c) for c in service_cats) + "]")
        lines.append(f"featured: {ys(bool(fd.get('featured')))}")
        if fd.get("featured-service-heading"):
            lines.append(f"featuredHeading: {ys(fd['featured-service-heading'])}")
        if fd.get("featured-service-text"):
            lines.append(f"featuredText: {ys(fd['featured-service-text'])}")
        lines.append(f"showOnSidebarMenu: {ys(bool(fd.get('show-on-sidebar-menu')))}")
        if fd.get("meta-title"):
            lines.append(f"metaTitle: {ys(fd['meta-title'])}")
        if fd.get("meta-description"):
            lines.append(f"metaDescription: {ys(fd['meta-description'])}")
        lines.append("contentBlocks:")
        for b in blocks:
            lines.append(f"  - body: {ys(b['body'])}")
            if "imageSrc" in b:
                lines.append(f"    imageSrc: {ys(b['imageSrc'])}")
            lines.append(f"    style: {ys(b['style'])}")
        if faqs:
            lines.append("faqs:")
            for f in faqs:
                lines.append(f"  - question: {ys(f['question'])}")
                lines.append(f"    answer: {ys(f['answer'])}")
        else:
            lines.append("faqs: []")
        lines.append("---")
        open(f"{OUT_SERVICES}/{slug}.md", "w", encoding="utf-8", newline="\n").write("\n".join(lines) + "\n")
        entries[slug] = {"blocks": blocks, "faqs": faqs}

    print(f"wrote {len(items)} services ({len(live_set)} live), {len(cats)} categories")
    print("list header:", local_or_cdn(LIST_HEADER_URL), "| hero:", local_or_cdn(LIST_HERO_URL))
    print("link retargets applied (raw occurrences in the CMS fields):")
    for old, n in count_retargets(raw_all).items():
        print(f"  {old} -> {blog.LINK_RETARGET[old]}: {n}")

    if CHECK:
        bad = []
        for slug in LIVE_ORDER:
            c = BeautifulSoup(open(f"{LIVE_DIR}/{slug}.html", encoding="utf-8").read(), "html.parser").select_one(".content")
            bl = entries[slug]["blocks"]
            has_body = [bool(b["body"]) for b in bl]
            has_img = ["imageSrc" in b for b in bl]
            # Renderer rule: text slots 1-2 and image wrappers 1-3 always exist; text 3-4 and image 4 only with content.
            want = (
                2 + int(has_body[2]) + int(has_body[3]),  # .services-content-rt (text blocks, empty ones included)
                3 + int(has_img[3]),  # .div-service-images wrappers
                sum(has_img),  # .div-service-images img
                len(entries[slug]["faqs"]),
            )
            got = (
                len(c.select(".services-content-rt")),
                len(c.select(".div-service-images")),
                len(c.select(".div-service-images img")),
                len(c.select(".faq-trigger-2")),
            )
            if want != got:
                bad.append((slug, f"rt/wrap/img/faq want {want} got {got}"))
        print(f"structure mismatches vs live (text, image wrappers, images, faqs): {len(bad)}")
        for s, why in bad:
            print("  ", s, why)


if __name__ == "__main__":
    main()
