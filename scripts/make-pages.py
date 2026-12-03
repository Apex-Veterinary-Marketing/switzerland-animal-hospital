"""Port every saved live page in client-docs/sitemap/urls.txt (except the homepage, which is
already built by hand from src/ported/home.html) into:
  - src/ported/pages/<route>.html   the live page content (scripts/port-home.py, assets localised)
  - src/pages/<route>.astro         BaseLayout + that markup, with the live <title> and meta description

Usage (repo root): python -I scripts/make-pages.py [--only <route-prefix>]
CMS-driven routes (blog, services, doctors, staff, when-to-see-a-vet, practice-information) are skipped; see the guards below.
Live HTML must already be in client-docs/live/pages/<route>.html (see the fetch step in client-docs/PROGRESS.md).
"""
import json, os, re, subprocess, sys
from urllib.parse import urlparse

sys.stdout.reconfigure(encoding="utf-8")
from bs4 import BeautifulSoup

HOST = "https://www.switzerlandanimalhospital.com"
ONLY = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None

urls = [u.strip() for u in open("client-docs/sitemap/urls.txt", encoding="utf-8") if u.strip()]
routes = []
for u in urls:
    path = urlparse(u).path.rstrip("/") or "/"
    if path == "/":
        continue  # homepage is hand-built in src/pages/index.astro
    if path == "/search":
        continue  # bare page (no header/footer on live): hand-built in src/pages/search.astro
    if path == "/blog" or path.startswith("/blog/"):
        continue  # CMS-driven: src/pages/blog.astro and src/pages/blog/[slug].astro (scripts/migrate-blog-content.py)
    if path == "/services" or path.startswith("/services/") or path.startswith("/services-categories/") or path == "/services-categories":
        continue  # CMS-driven: src/pages/services.astro, src/pages/services/[slug].astro, src/pages/services-categories/[slug].astro (scripts/migrate-services-content.py)
    if path.startswith(("/doctors/", "/staff/", "/when-to-see-a-vet/", "/practice-information/")):
        continue  # CMS-driven: src/pages/doctors/[slug].astro, staff/[slug].astro, when-to-see-a-vet/[slug].astro, practice-information/[slug].astro (scripts/migrate-cms-pages-content.py)
    if ONLY and not path.startswith(ONLY):
        continue
    routes.append(path)

built, skipped = [], []
for route in routes:
    live = f"client-docs/live/pages{route}.html"
    if not os.path.exists(live):
        skipped.append((route, "no live html"))
        continue
    name = "pages" + route  # e.g. pages/services/surgery
    subprocess.run([sys.executable, "-I", "scripts/port-home.py", live, name], check=True, stdout=subprocess.DEVNULL)
    # Webflow hides scroll-in elements with an inline opacity:0 until its IX2 entrance runs. The inner
    # pages don't replicate those entrances yet, so show the final resting state (see client-docs/PROGRESS.md).
    ported = f"src/ported/{name}.html"
    ported_html = open(ported, encoding="utf-8").read()
    open(ported, "w", encoding="utf-8").write(ported_html.replace(' style="opacity:0"', ""))
    soup = BeautifulSoup(open(live, encoding="utf-8").read(), "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else route
    meta = soup.find("meta", attrs={"name": "description"})
    desc = meta.get("content", "") if meta else ""
    depth = route.count("/") - 1
    up = "../" * (depth + 1)
    title_js = json.dumps(title, ensure_ascii=True)  # JS string literals, safe for quotes and non-ASCII
    desc_js = json.dumps(desc, ensure_ascii=True)
    astro = f'''---
// Exact replica of {HOST}{route} (the live Webflow page). Markup: src/ported/{name}.html,
// made by scripts/port-home.py from client-docs/live/pages{route}.html.
import BaseLayout from "{up}layouts/BaseLayout.astro";
import html from "{up}ported/{name}.html?raw";
import {{ getSiteInfo }} from "{up}lib/data/site";
import {{ withTrackingPhone }} from "{up}lib/utils/phone";

const site = await getSiteInfo();
---

<BaseLayout
  title={{{title_js}}}
  titleTemplate="full"
  description={{{desc_js}}}
  canonical={{`${{site.url}}{route}`}}
  breadcrumb={{false}}
>
  <Fragment set:html={{withTrackingPhone(html, site)}} />
</BaseLayout>
'''
    dest = f"src/pages{route}.astro"
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, "w", encoding="utf-8").write(astro)
    built.append(route)
    print("built", route)

print(f"\n{len(built)} pages built, {len(skipped)} skipped")
for r, why in skipped:
    print("skipped", r, why)
