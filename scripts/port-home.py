"""Port the saved live homepage (client-docs/live/home.html) into
src/ported/{header,home,footer}.html.

The replica keeps the live markup (class names, grid-cell ids, copy) and
renders it from the Astro components Header / Footer / pages/index. This script:
  - splits the body into the header, the page content, and everything after it
    (footer, mobile call bar, review widgets)
  - downloads every Webflow-CDN asset into public/images/site/ and points
    src / srcset / inline-style / video URLs at the local copy
  - turns links to the live domain into relative links
  - drops Webflow's runtime scripts and comments

Usage (repo root):  python -I scripts/port-home.py
"""
import json, os, re, sys, urllib.request, urllib.parse, html as htmlmod
sys.stdout.reconfigure(encoding="utf-8")
from bs4 import BeautifulSoup, Comment

ARGS = sys.argv[1:]
SRC = ARGS[0] if ARGS else "client-docs/live/home.html"  # optional: <live.html> <name> ports only that page's content to src/ported/<name>.html
SITE_HOSTS = (
    "https://www.switzerlandanimalhospital.com",
    "https://switzerlandanimalhospital.com",
    "http://www.switzerlandanimalhospital.com",
    "http://switzerlandanimalhospital.com",
)
CDN = re.compile(r"https://(?:cdn\.prod\.website-files\.com|uploads-ssl\.webflow\.com|assets-global\.website-files\.com)/[^\s\"'<>,]+")  # names can contain "(1)"
MAP_FILE = "client-docs/live/asset-map.json"
asset_map = json.load(open(MAP_FILE)) if os.path.exists(MAP_FILE) else {}
local_names = {}


def localise(url):
    url = htmlmod.unescape(url)
    if url in local_names:
        return local_names[url]
    base = urllib.parse.unquote(url.split("/")[-1].split("?")[0])
    clean = re.sub(r"^[0-9a-f]{24}_", "", base)
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", clean).strip("-").lower() or "file"
    path = f"public/images/site/{clean}"
    if asset_map.get(path, url) != url:  # same name, different file
        clean = re.sub(r"[^A-Za-z0-9._-]+", "-", base).lower()
        path = f"public/images/site/{clean}"
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            req = urllib.request.Request(url.replace(" ", "%20"), headers={"User-Agent": "Mozilla/5.0"})
            open(path, "wb").write(urllib.request.urlopen(req, timeout=60).read())
        except Exception as e:  # noqa
            print("  ! download failed", url, e)
    asset_map[path] = url
    local_names[url] = f"/images/site/{clean}"
    return local_names[url]


def _one(m):
    url = m.group(0)
    tail = ""
    if url.endswith(")") and "(" not in url:  # url(...) wrapper, not part of the name
        url, tail = url[:-1], ")"
    return localise(url) + tail


def fix_urls(text):
    return CDN.sub(_one, text)


soup = BeautifulSoup(open(SRC, encoding="utf-8").read(), "html.parser")
body = soup.body
# Webflow lightboxes keep their image(s) in a <script class="w-json">: turn each into a[data-lightbox]
# (group name) whose href is the image itself; lightboxes with no items stay inert, like on the live site.
for a in body.select("a.w-lightbox"):
    js = a.find("script", class_="w-json")
    try:
        data = json.loads(js.string) if js and js.string else {}
    except ValueError:
        data = {}
    items = data.get("items") or []
    if items and items[0].get("url"):
        a["href"] = items[0]["url"]
        a["data-lightbox"] = data.get("group") or "single"
for x in body.find_all(["script", "noscript"]):
    # a page-level Cherry widget init (the Cherry page) is part of the page, not of Webflow's runtime
    if x.name == "script" and x.find_parent(class_="content") and "_hw(" in (x.string or ""):
        continue
    # the GTM noscript iframe lives in the header's embed (kept, empty); GoogleTagManager.astro renders it
    x.decompose()
for c in body.find_all(string=lambda t: isinstance(t, Comment)):
    c.extract()
for el in body.find_all(True):
    for attr in ("src", "href", "poster", "data-poster-url"):
        v = el.get(attr)
        if v:
            for h in SITE_HOSTS:
                if v.startswith(h):
                    v = v[len(h):] or "/"
            el[attr] = fix_urls(v)
    if el.get("srcset"):
        el["srcset"] = fix_urls(el["srcset"])
    if el.get("data-video-urls"):
        el["data-video-urls"] = ",".join(localise(u) for u in el["data-video-urls"].split(","))
    if el.get("style"):
        el["style"] = fix_urls(el["style"])

# hero poster lives on a different Webflow site id: fix_urls handles any website-files host
children = [c for c in body.children if getattr(c, "name", None)]
header = next((c for c in children if "header" in (c.get("class") or [])), None)
content = next((c for c in children if "content" in (c.get("class") or [])), None) or next((c for c in children if c.name != "style" and c is not header and "footer" not in (c.get("class") or [])), None)
# the trailing <style> is the UserWay position rule from the site's footer code: it lives in site.css
after = [c for c in children if c is not header and c is not content and c.name != "style"]


def out(name, nodes):
    text = "".join(str(n) for n in nodes)
    dest = f"src/ported/{name}.html"
    os.makedirs(os.path.dirname(dest), exist_ok=True)  # names may be nested, e.g. pages/services/surgery
    open(dest, "w", encoding="utf-8").write(text)
    print(name, len(text), "bytes")


if len(ARGS) > 2 and ARGS[2] == "chrome":
    # inner-page header + footer (the homepage's own differ: special-offers box, scroll bar)
    out("header-inner", [header])
    out("footer-inner", after)
elif ARGS:
    # some pages keep a section (e.g. Call Or Visit Us) between .content and the footer: it belongs to the page
    idx = children.index(content)
    extras = []
    for c in children[idx + 1:]:
        if "footer" in (c.get("class") or []):
            break
        extras.append(c)
    out(ARGS[1], [content] + extras)
else:
    out("header", [header])
    out("home", [content])
    out("footer", after)
json.dump(asset_map, open(MAP_FILE, "w"), indent=1)
print("title:", soup.title.get_text() if soup.title else "")
print(len(local_names), "assets localised")
