"""One-time migration: Webflow CMS exports -> committed Astro content for the CMS-driven pages:
  doctors, staff, when-to-see-a-vet, practice-information (and the social-links collection that feeds it).

Reads (gitignored, local only):
  client-docs/webflow/doctors.json                4 items (all live)
  client-docs/webflow/staff.json                  3 items (unfilled Webflow placeholders; live pages show them too)
  client-docs/webflow/when-to-see-a-vet.json      16 items (all live)
  client-docs/webflow/practice-information.json   1 item (live)
  client-docs/webflow/social-links.json           7 items (3 non-draft with a link: live header, footer and practice page)
  client-docs/live/asset-map.json                 local public path -> Webflow CDN url (via migrate-blog-content.py)
  client-docs/live/pages/<route>.html             saved live pages (the live set, and --check)
  src/ported/pages/<route>.html                   ported live markup (body check in --check)
  dist/<route>.html                               built pages (full-page check in --check; run after npm run build)
Writes (committed):
  src/content/doctors/<slug>.md
  src/content/staff/<slug>.md
  src/content/when-to-see-a-vet/<slug>.md         body = the CMS content-block-1 (HTML), like the blog posts
  src/content/practice-information/<slug>.md
  src/content/social-links/<slug>.md

Rules (every one is also described in client-docs/PROGRESS.md):
  - Only live items get pages. Every CMS item in these exports is live (non-draft) except the social links, where
    the four drafts (tiktok, linkedin, youtube, twitter) have no link and no page.
  - Images: /images/site/<file> paths from the asset map; srcset variants when the public folder has them
    (same rule as the blog header: -p-500/800/1080/1600 that exist, then the original at its natural width).
  - Links are rewritten exactly as in the blog migration (LINK_RETARGET, absolute to relative, CDN to local).
  - The social list on the practice page is the live order (google, facebook, instagram): `order` in social-links.

Usage (repo root): python -I scripts/migrate-cms-pages-content.py [--check]
--check: body match against the ported live markup, and (when dist/ exists) the full normalised page against live.
"""
import glob, importlib.util, json, os, re, sys
from urllib.parse import urlparse

sys.stdout.reconfigure(encoding="utf-8")
from bs4 import BeautifulSoup
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("blog_migrate", os.path.join(HERE, "migrate-blog-content.py"))
blog = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(blog)  # shared helpers: asset map, rich-text normalisation, LINK_RETARGET

CHECK = "--check" in sys.argv
LIVE = "client-docs/live/pages"
WEBFLOW = "client-docs/webflow"
SITE = "https://www.switzerlandanimalhospital.com"

# Live social order (the live header and footer list google, facebook, instagram in this order).
SOCIAL_ORDER = ["google", "facebook", "instagram"]
SOCIAL_ICON = {"google": "google", "facebook": "facebook", "instagram": "instagram"}


def ys(v):
    """A YAML double-quoted scalar (JSON string escapes are valid YAML), or a bool/number as YAML."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(v)
    return json.dumps(v, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def local_or_cdn(url, warn=True):
    if not url:
        return ""
    local = blog.local_name_for(url)
    if not local:
        if warn:
            print("WARNING no local file for", url)
        return url
    return local


def srcset_for(local):
    """Webflow's responsive variants of a local image: the -p-N files that exist (500..2000), then the original."""
    base, ext = os.path.splitext(local)
    sizes = [w for w in (500, 800, 1080, 1600, 2000) if os.path.exists("public" + f"{base}-p-{w}{ext}")]
    if not sizes:
        return None
    natural = Image.open("public" + local).size[0]
    return ", ".join(f"{base}-p-{w}{ext} {w}w" for w in sizes) + f", {local} {natural}w"


def live_slugs(route):
    return {os.path.basename(p)[:-5] for p in glob.glob(f"{LIVE}/{route}/*.html")}


def write(path, frontmatter, body=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = ["---"] + [f"{k}: {v}" for k, v in frontmatter] + ["---"]
    text = "\n".join(lines) + "\n" + (body.strip() + "\n" if body else "")
    open(path, "w", encoding="utf-8", newline="\n").write(text)


def load(name):
    return json.load(open(f"{WEBFLOW}/{name}.json", encoding="utf-8"))["items"]


def fd_img(fd, key):
    v = fd.get(key)
    return v["url"] if isinstance(v, dict) and v.get("url") else None


def main():
    checks = []  # (route, kind, want, got)
    counts = {}

    # ---- doctors -------------------------------------------------------------------------------------------
    doctors = load("doctors")
    assert {i["fieldData"]["slug"] for i in doctors} == live_slugs("doctors"), "doctor set differs from live"
    for item in doctors:
        fd = item["fieldData"]
        slug = fd["slug"]
        img = local_or_cdn(fd_img(fd, "main-image"))
        bio = blog.localise_body(fd.get("bio") or "")
        bio_short = blog.localise_body(fd.get("bio-short") or "")
        fm = [
            ("name", ys(fd["name"])),
            ("shortName", ys(fd.get("short-name") or fd["name"])),
            ("bioShort", ys(bio_short)),
            ("bio", ys(bio)),
            ("imageSrc", ys(img)),
        ]
        ss = srcset_for(img) if img.startswith("/") else None
        if ss:
            fm.append(("imageSrcset", ys(ss)))
        fm.append(("showOnHome", ys(bool(fd.get("show-on-home")))))
        write(f"src/content/doctors/{slug}.md", fm)
        checks.append(("doctors/" + slug, "bio", bio, f"src/ported/pages/doctors/{slug}.html", ".content-rt"))
    counts["doctors"] = len(doctors)

    # ---- staff ---------------------------------------------------------------------------------------------
    staff = load("staff")
    assert {i["fieldData"]["slug"] for i in staff} == live_slugs("staff"), "staff set differs from live"
    for item in staff:
        fd = item["fieldData"]
        slug = fd["slug"]
        img = local_or_cdn(fd_img(fd, "image"))
        bio = blog.localise_body(fd.get("bio") or "")
        fm = [("name", ys(fd["name"])), ("position", ys(fd.get("position") or "")), ("imageSrc", ys(img)), ("bio", ys(bio))]
        write(f"src/content/staff/{slug}.md", fm)
        checks.append(("staff/" + slug, "bio", bio, f"src/ported/pages/staff/{slug}.html", ".content-rt"))
    counts["staff"] = len(staff)

    # ---- when-to-see-a-vet ---------------------------------------------------------------------------------
    visits = load("when-to-see-a-vet")
    assert {i["fieldData"]["slug"] for i in visits} == live_slugs("when-to-see-a-vet"), "when-to-see set differs from live"
    for item in visits:
        fd = item["fieldData"]
        slug = fd["slug"]
        assert not fd.get("content-block-2") and not fd.get("contant-image-2"), f"{slug}: slot 2 is used (not rendered yet)"
        cover = local_or_cdn(fd_img(fd, "page-cover-image"))
        img = local_or_cdn(fd_img(fd, "contant-image-1"))
        body = blog.localise_body(fd.get("content-block-1") or "")
        fm = [
            ("name", ys(fd["name"])),
            ("h1", ys(fd["h1"])),
            ("metaTitle", ys(fd.get("meta-title") or "")),
            ("metaDescription", ys(fd.get("meta-description") or "")),
            ("draft", "false" if not item["isDraft"] else "true"),
            ("pageCoverSrc", ys(cover)),
            ("imageSrc", ys(img)),
        ]
        ss = srcset_for(img) if img.startswith("/") else None
        if ss:
            fm.append(("imageSrcset", ys(ss)))
        write(f"src/content/when-to-see-a-vet/{slug}.md", fm, body)
        checks.append(("when-to-see-a-vet/" + slug, "body", body, f"src/ported/pages/when-to-see-a-vet/{slug}.html", ".w-richtext"))
    counts["when-to-see-a-vet"] = len(visits)

    # ---- social links (the collection the practice page reads) --------------------------------------------
    links = load("social-links")
    for item in links:
        fd = item["fieldData"]
        slug = fd["slug"]
        live = not item["isDraft"] and bool(fd.get("link"))
        fm = [("name", ys(fd["name"])), ("draft", ys(not live))]
        if live:
            fm.append(("icon", ys(SOCIAL_ICON[slug])))
            fm.append(("link", ys(fd["link"])))
            fm.append(("order", str(SOCIAL_ORDER.index(slug))))
        write(f"src/content/social-links/{slug}.md", fm)
    counts["social-links"] = len(links)
    assert {i["fieldData"]["slug"] for i in links if not i["isDraft"] and i["fieldData"].get("link")} == set(SOCIAL_ORDER)

    # ---- practice information ------------------------------------------------------------------------------
    practice = load("practice-information")
    assert [i["fieldData"]["slug"] for i in practice] == ["switzerland-animal-hospital"]
    assert {"switzerland-animal-hospital"} == live_slugs("practice-information")
    for item in practice:
        fd = item["fieldData"]
        slug = fd["slug"]
        assert not fd.get("after-hours-2"), "after-hours content is not rendered yet (no live sample)"
        fm = [
            ("name", ys(fd["name"])),
            ("phone", ys(fd["phone-number"])),
            ("callTrackingNumber", ys(fd["call-tracking-number"])),
            ("email", ys(fd.get("email") or "")),
            ("address", ys(fd["address"])),
            ("addressLine2", ys(fd.get("address-line-2") or "")),
            ("addressLink", ys(fd["address-link"])),
            ("hoursHtml", ys(blog.localise_body(fd.get("hours-2") or ""))),
            ("mapEmbedLink", ys(fd["map-embed-link"])),
            ("googleReviewsLink", ys(fd.get("google-reviews-link") or "")),
            ("facebookReviewsLink", ys(fd.get("facebook-reviews-link") or "")),
            ("yelpReviewLink", ys(fd.get("yel-review-link") or "")),
            ("mobileVet", ys(bool(fd.get("mobile-vet")))),
        ]
        write(f"src/content/practice-information/{slug}.md", fm)
    counts["practice-information"] = len(practice)

    for k, v in counts.items():
        print(f"wrote {v} {k} items")

    if CHECK:
        bad = []
        for route, kind, body, ported, sel in checks:
            if not os.path.exists(ported):
                bad.append((route, "no ported page"))
                continue
            want = BeautifulSoup(open(ported, encoding="utf-8").read(), "html.parser").select_one(sel)
            got = BeautifulSoup(f'<div class="x">{body}</div>', "html.parser").select_one(".x")
            if want is None or want.decode_contents().replace(" ", "") != got.decode_contents().replace(" ", ""):
                bad.append((route, f"{kind} differs from ported {sel}"))
        print(f"body mismatches vs ported live: {len(bad)} of {len(checks)}")
        for r, why in bad:
            print("  ", r, why)

        # Full pages: dist/<route>.html (built) against the live saved page, normalised like the services check.
        pages = {
            "doctors": [f"/doctors/{s}" for s in live_slugs("doctors")],
            "staff": [f"/staff/{s}" for s in live_slugs("staff")],
            "when-to-see-a-vet": [f"/when-to-see-a-vet/{s}" for s in live_slugs("when-to-see-a-vet")],
            "practice-information": ["/practice-information/switzerland-animal-hospital"],
        }
        if not os.path.isdir("dist"):
            print("dist/ not built: full-page check skipped (run npm run build first)")
            return
        ok, diffs = 0, []
        for group, routes in pages.items():
            for route in routes:
                d = f"dist{route}.html"
                if not os.path.exists(d):
                    diffs.append((route, "no dist page"))
                    continue
                a = region(BeautifulSoup(open(d, encoding="utf-8").read(), "html.parser"))
                b = region(BeautifulSoup(open(f"{LIVE}{route}.html", encoding="utf-8").read(), "html.parser"))
                na, nb = norm(a), norm(b)
                if na == nb:
                    ok += 1
                else:
                    i = next((k for k in range(min(len(na), len(nb))) if na[k] != nb[k]), min(len(na), len(nb)))
                    diffs.append((route, f"dist {len(na)} vs live {len(nb)} at {i}: {na[max(0, i - 80):i + 80]!r} | {nb[max(0, i - 80):i + 80]!r}"))
        total = sum(len(r) for r in pages.values())
        print(f"full pages identical to live (normalised): {ok} of {total}")
        for r, why in diffs:
            print("  MISMATCH", r, why[:500])


def loc(u):
    """CDN urls map to the local public path; local paths (the built pages) are already final."""
    if not u.startswith("http"):
        return u
    return local_or_cdn(u, warn=False) or u


def norm(el):
    """Normalise a live or built region: local asset paths, no Webflow ids, tel and host, whitespace."""
    for t in el.find_all(True):
        for a in ("src", "srcset"):
            if t.get(a):
                if a == "srcset":
                    t[a] = ", ".join(" ".join([loc(x.split(" ")[0])] + x.split(" ")[1:]) for x in re.split(r",\s*", t[a]))
                else:
                    t[a] = loc(t[a])
    for t in el.find_all(True):
        for a in ["data-w-id", "data-wf-page", "data-wf-element-id", "data-wf-domain", "data-wf-site"]:
            if a in t.attrs:
                del t.attrs[a]
        if t.name in ("ul", "ol") and t.get("role") == "list":
            del t["role"]
    for t in el.find_all("a"):
        h = t.get("href")
        if h and h.startswith("tel:"):
            t["href"] = "tel:TRACKING"
        elif h:
            t["href"] = re.sub(r"^https?://(www\.)?switzerlandanimalhospital\.com", "", h) or "/"
    s = el.decode_contents()
    s = re.sub(r">\s+<", "><", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def region(soup):
    c = soup.select_one(".content")
    if c is not None:
        return c
    g = soup.select_one(".general-section")
    return g if g is not None else soup


if __name__ == "__main__":
    main()
