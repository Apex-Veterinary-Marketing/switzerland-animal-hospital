// Live-markup rendering of the Webflow blog from committed content (src/content/blog).
// Every string here reproduces the markup the live Webflow page prints (class names,
// attribute order, pager and card structure). Templates: src/templates/blog-post.html,
// src/templates/blog-list.html. Verified against client-docs/live/pages (see client-docs/PROGRESS.md).
import type { CollectionEntry } from "astro:content";
import { getAllPosts, postHref } from "./data/blog";

type Post = CollectionEntry<"blog">;

/** Posts per listing page (live: 2). */
export const BLOG_PER_PAGE = 2;
/** The live collection list only shows the newest 10 posts = 5 pages (live: /blog?3466fc2e_page=1..5). */
export const BLOG_LIST_LIMIT = 10;
/** "Our Latest Stories" row on every post: the 3 first posts in the live list order. */
export const BLOG_LATEST_COUNT = 3;
export const PAGE_PARAM = "3466fc2e_page";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

export const escapeHtml = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** "2025-09-12" -> "September 12, 2025" (the date the live site prints). */
export function formatDisplayDate(iso: string) {
  const [y, m, d] = iso.split("-").map(Number);
  return `${MONTHS[m - 1]} ${d}, ${y}`;
}

/** Posts in the live list order (the Webflow CMS order), drafts and scheduled posts excluded. */
export async function livePosts(): Promise<Post[]> {
  return (await getAllPosts()).sort((a, b) => (a.data.listOrder ?? 0) - (b.data.listOrder ?? 0));
}

export function postDate(post: Post) {
  return formatDisplayDate(post.data.displayDate ?? post.data.pubDate.toISOString().slice(0, 10));
}

/** One blog card (.blog-posts-card). `current` marks the card of the post being shown. */
export function cardHtml(post: Post, current = false) {
  const cls = current ? "blog-post-wrapper w-inline-block w--current" : "blog-post-wrapper w-inline-block";
  const aria = current ? ' aria-current="page"' : "";
  const img = post.data.cardImage ? `<img alt="" class="blog-post-image" loading="lazy" src="${escapeHtml(post.data.cardImage)}"/>` : "";
  return (
    `<div class="blog-posts-card w-dyn-item" role="listitem">` +
    `<a${aria} class="${cls}" href="${postHref(post)}">${img}` +
    `<div class="card-content"><div class="blog-post-date">${postDate(post)}</div>` +
    `<h2 class="blog-post-title">${escapeHtml(post.data.name)}</h2>` +
    `<p>${escapeHtml(post.data.postSummary ?? "")}</p>` +
    `<div class="read-more-wrap"><div class="read-more-link">Read More →</div></div></div></a></div>`
  );
}

/** "Our Latest Stories": the first BLOG_LATEST_COUNT posts in the live order, on every post page. */
export function latestHtml(posts: Post[], currentSlug?: string) {
  const cards = posts.slice(0, BLOG_LATEST_COUNT).map((p) => cardHtml(p, p.id === currentSlug)).join("");
  return `<div class="blog-posts mt-3 w-dyn-list"><div class="grid-3 blog-template w-dyn-items" role="list">${cards}</div></div>`;
}

/** The header photo of a post (.blog-main-image-2), with the Webflow responsive variants when the live page had them. */
export function headerImageHtml(post: Post) {
  const src = post.data.headerImage ?? post.data.cardImage;
  if (!src) return "";
  const sizes = post.data.headerSrcset ? ` sizes="(max-width: 767px) 100vw, (max-width: 991px) 95vw, 940px"` : "";
  const srcset = post.data.headerSrcset ? ` srcset="${escapeHtml(post.data.headerSrcset)}"` : "";
  return `<img alt="" class="blog-main-image-2" loading="lazy"${sizes} src="${escapeHtml(src)}"${srcset}/>`;
}

/** A post page: the Webflow template with this post's title, date, header photo, body and latest stories. */
export function postPageHtml(template: string, post: Post, latest: Post[]) {
  return template
    .replace("{{NAME}}", escapeHtml(post.data.name))
    .replace("{{DATE}}", postDate(post))
    .replace("{{HEADER_IMG}}", headerImageHtml(post))
    .replace("{{BODY}}", post.body ?? "")
    .replace("{{LATEST}}", latestHtml(latest, post.id));
}

const PAGER_PREV_ICON = `<svg class="w-pagination-previous-icon" height="12px" transform="translate(0, 1)" viewBox="0 0 12 12" width="12px" xmlns="http://www.w3.org/2000/svg"><path d="M8 10L4 6l4-4" fill="none" fill-rule="evenodd" stroke="currentColor"></path></svg>`;
const PAGER_NEXT_ICON = `<svg class="w-pagination-next-icon" height="12px" transform="translate(0, 1)" viewBox="0 0 12 12" width="12px" xmlns="http://www.w3.org/2000/svg"><path d="M4 2l4 4-4 4" fill="none" fill-rule="evenodd" stroke="currentColor"></path></svg>`;

function pagerHtml(page: number, total: number, hidden: boolean) {
  const prev =
    page > 1
      ? `<a aria-label="Previous Page" class="w-pagination-previous button button-color" href="?${PAGE_PARAM}=${page - 1}">${PAGER_PREV_ICON}<div class="w-inline-block">Previous</div></a>`
      : "";
  const next =
    page < total
      ? `<a aria-label="Next Page" class="w-pagination-next button button-color" href="?${PAGE_PARAM}=${page + 1}"><div class="w-inline-block">Next</div>${PAGER_NEXT_ICON}</a><link href="?${PAGE_PARAM}=${page + 1}" rel="prerender"/>`
      : "";
  return `<div aria-label="List" class="w-pagination-wrapper mt-4" role="navigation" data-blog-page="${page}"${hidden ? " hidden" : ""}>${prev}${next}</div>`;
}

/**
 * The listing (live /blog and /blog?3466fc2e_page=N). Every page is rendered into the one document
 * with [hidden] except page 1; the tiny script in blog.astro shows the page the query names.
 * Page 6+ is the live empty state (the list only holds 5 pages).
 */
export async function listingHtml(template: string) {
  const posts = (await livePosts()).slice(0, BLOG_LIST_LIMIT);
  const total = Math.ceil(posts.length / BLOG_PER_PAGE);
  // Webflow's .grid-2 / .w-pagination-wrapper set display themselves, so [hidden] needs !important.
  let out = `<style>[data-blog-page][hidden]{display:none!important}</style>`;
  for (let page = 1; page <= total; page++) {
    const cards = posts.slice((page - 1) * BLOG_PER_PAGE, page * BLOG_PER_PAGE).map((p) => cardHtml(p)).join("");
    out +=
      `<div role="list" class="grid-2 w-dyn-items" data-blog-page="${page}"${page > 1 ? " hidden" : ""}>${cards}</div>` +
      pagerHtml(page, total, page > 1);
  }
  out +=
    `<div class="w-dyn-empty" data-blog-page="overflow" hidden><div>No items found.</div></div>` +
    `<div aria-label="List" class="w-pagination-wrapper mt-4" role="navigation" data-blog-page="overflow" hidden>` +
    `<a aria-label="Previous Page" class="w-pagination-previous button button-color" href="?${PAGE_PARAM}=${total}">${PAGER_PREV_ICON}<div class="w-inline-block">Previous</div></a></div>`;
  return template.replace("{{LIST}}", out);
}

export const LISTING_SCRIPT = `
(function () {
  var m = /[?&]${PAGE_PARAM}=(\\d+)/.exec(location.search);
  var n = m ? Number(m[1]) : 1;
  var key = n >= 1 && n <= ${BLOG_LIST_LIMIT / BLOG_PER_PAGE} ? String(n) : "overflow";
  var els = document.querySelectorAll("[data-blog-page]");
  // Remove the other pages rather than hiding them: live only holds the requested page's cards in the DOM.
  for (var i = 0; i < els.length; i++) {
    if (els[i].getAttribute("data-blog-page") !== key) els[i].remove();
    else els[i].hidden = false;
  }
})();`;
