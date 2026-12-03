// Live-markup rendering of the Webflow services from committed content (src/content/services and
// src/content/service-categories). Templates: src/templates/service-page.html and src/templates/service-list.html.
// Content: scripts/migrate-services-content.py (from the CMS export). Verified against client-docs/live/pages/services*
// (see client-docs/PROGRESS.md).
import { getCollection, type CollectionEntry } from "astro:content";
import { escapeHtml } from "./blog-render";

export type Service = CollectionEntry<"services">;
export type ServiceCategory = CollectionEntry<"serviceCategories">;

export const SERVICE_BASE = "/services";
export const CATEGORY_BASE = "/services-categories";
export const SERVICE_PRE_HEADING = "We are here to help";
/** The header photo of the services index and the category pages (not a CMS field; the same on every list page). */
export const LIST_HEADER_SRC = "/images/site/img_5573op2.jpg";
/** The mobile hero decoration of the category pages (not on the index). */
export const LIST_HERO_SRC = "/images/site/template-hero-image.svg";

/** Live services: the CMS items that are not drafts (the 16 live pages), in the live order. */
export async function liveServices(): Promise<Service[]> {
  const services = await getCollection("services", (s) => !s.data.draft);
  return services.sort((a, b) => (a.data.order ?? 0) - (b.data.order ?? 0));
}

/** A text slot. An empty slot still prints its (empty) block when the live page does; see blocksHtml. */
function textHtml(body: string) {
  return body
    ? `<div class="services-content-block-4"><div class="services-content-rt w-richtext">${body}</div></div>`
    : `<div class="services-content-block-4"><div class="services-content-rt w-dyn-bind-empty w-richtext"></div></div>`;
}

/**
 * An image slot. The live page prints an empty 640px wrapper when the CMS slot has no image; that wrapper is
 * the blank space, so an empty slot prints nothing here (photos sit in the text blocks instead).
 */
function imageHtml(src?: string) {
  if (!src) return "";
  return `<div class="div-service-images"><img alt="" class="image-fluid-4 rounded-corners services" loading="lazy" src="${escapeHtml(src)}"/></div>`;
}

/** The FAQ accordion (live: service-faqs-content). Answers are the CMS rich text. */
export function faqHtml(faqs: Service["data"]["faqs"]) {
  if (!faqs.length) return "";
  const items = faqs
    .map(
      (f) =>
        `<div class="faq-trigger-2"><div class="faq-header"><h4 class="faq-title-2">${escapeHtml(f.question)}</h4>` +
        `<div class="accordion-icon-3 w-icon-dropdown-toggle"></div></div>` +
        `<div class="faq-content"><div class="page-rt w-richtext">${f.answer}</div></div></div>`
    )
    .join("");
  return `<div class="service-faqs-content"><h3 class="heading-43">Frequently Asked Questions</h3>${items}</div>`;
}

/**
 * The content slots in the live order: for slots 1-4, the text block then the image wrapper, with the FAQ before slot 4.
 * The live page always prints text slots 1-2 and image wrappers 1-3 (empty when the CMS slot is empty); text slots
 * 3-4 and image slot 4 are printed only when the CMS slot has content. (Checked against all 16 live pages.)
 */
export function blocksHtml(service: Service) {
  const slots = service.data.contentBlocks;
  let out = "";
  for (let i = 0; i < 4; i++) {
    const slot = slots[i];
    const body = slot?.body ?? "";
    const imageSrc = slot?.imageSrc;
    if (i === 3) out += faqHtml(service.data.faqs);
    if (i < 2 || body) out += textHtml(body);
    if (i < 3 || imageSrc) out += imageHtml(imageSrc);
  }
  return out;
}

/** A service page (/services/<slug>): the template with this service's name, header photo and content slots. */
export function servicePageHtml(template: string, service: Service) {
  const header = service.data.pageHeaderSrc
    ? `<img alt="" class="page-header-background-image" loading="lazy" src="${escapeHtml(service.data.pageHeaderSrc)}"/>`
    : "";
  return template
    .replace("{{NAME}}", () => escapeHtml(service.data.name))
    .replace("{{HEADER_IMG}}", () => header)
    .replace("{{BLOCKS}}", () => blocksHtml(service));
}

/**
 * One service card (live: .services-grid > .w-dyn-item). The index cards carry the "dark" button, the category cards don't.
 */
export function cardHtml(service: Service, dark: boolean) {
  const icon = service.data.serviceIconSrc
    ? `<div class="service-link-icon-wrapper"><img src="${escapeHtml(service.data.serviceIconSrc)}" loading="lazy" alt="" class="graphic-icon service-link-icon"/></div>`
    : `<div class="service-link-icon-wrapper"></div>`;
  return (
    `<div role="listitem" class="w-dyn-item"><a href="${SERVICE_BASE}/${service.id}" class="service-link-block w-inline-block">` +
    `${icon}<h1 class="service-link-heading">${escapeHtml(service.data.name)}</h1>` +
    `<div class="button button-color service-link-button${dark ? " dark" : ""}">Learn More</div></a></div>`
  );
}

/**
 * The services index ("index": no mobile hero, dark card buttons) or a category page ("category": mobile hero,
 * plain card buttons) with the list template.
 */
export function serviceListHtml(template: string, heading: string, services: Service[], variant: "index" | "category") {
  const category = variant === "category";
  const heroHtml = category ? `<img src="${LIST_HERO_SRC}" loading="lazy" width="300" height="56" alt="" class="hero-deco-mobile"/>` : "";
  return template
    .replace("{{NAME}}", () => escapeHtml(heading))
    .replace("{{HEADER_SRC}}", () => LIST_HEADER_SRC)
    .replace("{{HERO_DECO}}", () => heroHtml)
    .replace("{{CARDS}}", () => services.map((s) => cardHtml(s, !category)).join(""));
}

/** The live services of one category, in the live order. */
export function categoryServices(services: Service[], category: ServiceCategory) {
  return services.filter((s) => s.data.serviceCategory.some((ref) => ref.id === category.id));
}
