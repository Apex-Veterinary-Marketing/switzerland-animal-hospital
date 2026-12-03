"""Structural diff of built pages against the saved live Webflow pages (Switzerland site).

Same token comparison as scripts/compare-live.py (tag + classes + text + link targets + image
names, in order; Webflow runtime plumbing ignored), but for this site's build layout:
  live:  client-docs/live/pages<route>.html           (route from client-docs/sitemap/urls.txt)
  built: dist<route>.html                             (build.format 'file', trailingSlash 'never')

Usage: python -I scripts/compare-pages.py [route-prefix ...]   (default: all sitemap routes)
Prints one line per page: OK, or the number of differing lines and the first few.
"""
import difflib, os, re, sys, urllib.parse
from bs4 import BeautifulSoup, NavigableString, Comment

sys.stdout.reconfigure(encoding="utf-8")
LIVE = "client-docs/live/pages"
DIST = os.environ.get("DIST", "dist")
IGNORE_CLASSES = {"ix", "w-dyn-list", "w-dyn-items", "w-dyn-item", "w--current", "is-revealed"}
DROP = ".skip-link, .header, .footer, #scheduled-popup, script, style, noscript, link, #floatingEstimator, .w-condition-invisible, .w-dyn-bind-empty, .w-dyn-hide, [hidden]"
CMS_IMG_CLASSES = {"blog-post-image", "graphic-icon", "staff-image", "image-fluid", "page-header-background-image", "blog-main-image", "blog-main-image-2", "service-image", "content-image"}


def img_name(src):
    if "/_astro/" in src or "/images/cms/" in src:
        return "(cms)"
    n = urllib.parse.unquote(src.split("?")[0].split("/")[-1])
    n = re.sub(r"^[0-9a-f]{24}_", "", n)
    n = re.sub(r"(-p-\d+)?\.(jpe?g|png|webp|avif|gif|svg)$", "", n, flags=re.I)
    n = re.sub(r"\.[0-9a-f]{6,}.*$|_[A-Za-z0-9]{6,}$", "", n)
    return re.sub(r"[^a-z0-9]", "", n.lower())[:24]


def tokens(path):
    s = BeautifulSoup(open(path, encoding="utf-8").read(), "html.parser")
    b = s.body
    for x in b.select(DROP):
        x.decompose()
    for c in b.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()
    out = []

    def walk(el):
        for c in el.children:
            if isinstance(c, NavigableString):
                t = " ".join(c.split())
                if t:
                    out.append("T " + t)
                continue
            cls = [k for k in c.get("class", []) if k not in IGNORE_CLASSES]
            if c.name == "main" or (c.name == "div" and not cls and not c.get("id", "").startswith("w-node")):
                walk(c)
                continue
            tag = c.name + ("." + ".".join(sorted(cls)) if cls else "")
            if c.name == "a":
                h = c.get("href", "")
                h = re.sub(r"^https?://(www\.)?switzerlandanimalhospital\.com", "", h).rstrip("/") or "/"
                if h.startswith("tel:"):
                    h = "tel:"
                if "website-files.com" in h or h.startswith("/images/site/"):
                    h = "(asset) " + img_name(h.replace("%20", "-"))
                if "w-lightbox" in cls:
                    h = "(lightbox)"
                tag += f" href={h}"
            if c.name == "img":
                tag += " img=" + ("(cms)" if set(c.get("class") or []) & CMS_IMG_CLASSES else img_name(c.get("src", "")))
            if c.name in ("input", "textarea", "select"):
                tag += f" name={c.get('name')} type={c.get('type')}"
            out.append(tag)
            walk(c)

    walk(b)
    return out


routes = []
for u in open("client-docs/sitemap/urls.txt", encoding="utf-8"):
    u = u.strip()
    if not u:
        continue
    p = urllib.parse.urlparse(u).path.rstrip("/") or "/"
    routes.append(p)
if len(sys.argv) > 1:
    routes = [r for r in routes if any(r.startswith(a) for a in sys.argv[1:])]

total = 0
for r in routes:
    lf = f"{LIVE}{'' if r == '/' else r}.html" if r != "/" else f"{LIVE}/index.html"
    df = f"{DIST}/index.html" if r == "/" else f"{DIST}{r}.html"
    if not os.path.exists(lf):
        print(f"{r}: NO LIVE HTML")
        total += 1
        continue
    if not os.path.exists(df):
        print(f"{r}: NOT BUILT")
        total += 1
        continue
    a, b = tokens(lf), tokens(df)
    diff = [d for d in difflib.unified_diff(a, b, lineterm="", n=0) if d[:1] in "+-" and not d.startswith(("+++", "---"))]
    if diff:
        total += 1
        print(f"{r}: {len(diff)} diff lines")
        for d in diff[:8]:
            print("    " + d[:150])
    else:
        print(f"{r}: OK")
print(f"-- {total} page(s) differ")
