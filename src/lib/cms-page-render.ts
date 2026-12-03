// Live-markup rendering of the CMS-driven pages from committed content: doctors, staff, when-to-see-a-vet and
// practice-information (plus the social links the practice page lists). Templates: src/templates/doctor-page.html,
// staff-page.html, when-to-see-a-vet.html, practice-information.html. Content: scripts/migrate-cms-pages-content.py.
// Verified against client-docs/live/pages (see client-docs/PROGRESS.md).
import { escapeHtml } from "./blog-render";
import { toTelHref } from "./utils/phone";

/** Every {{TOKEN}} is replaced with a function (not a string) so "$" in CMS text is kept as written. */
function fill(template: string, values: Record<string, string>) {
  let out = template;
  for (const [token, value] of Object.entries(values)) {
    out = out.replaceAll(`{{${token}}}`, () => value);
  }
  return out;
}

// ---- doctors -----------------------------------------------------------------------------------------------

type Doctor = {
  name: string;
  shortName?: string;
  imageSrc?: string;
  imageSrcset?: string;
  bio: string;
};

/** The two headshots the live page prints: a hidden one (w-condition-invisible) and the visible one. */
function doctorImagesHtml(d: Doctor) {
  if (!d.imageSrc) return "";
  const srcset = d.imageSrcset ? ` srcset="${escapeHtml(d.imageSrcset)}"` : "";
  const src = escapeHtml(d.imageSrc);
  return (
    `<img alt="Doctor's Headshot" class="image-fluid rounded-corners w-condition-invisible" loading="lazy" sizes="100vw" src="${src}"${srcset}/>` +
    `<img alt="Doctor's Headshot" class="image-fluid rounded-corners" loading="lazy" sizes="(max-width: 479px) 87vw, (max-width: 767px) 71vw, (max-width: 991px) 70vw, (max-width: 1279px) 48vw, 575px" src="${src}"${srcset}/>`
  );
}

export function doctorPageHtml(template: string, d: Doctor) {
  return fill(template, {
    NAME: escapeHtml(d.name),
    SHORT: escapeHtml(d.shortName || d.name),
    IMAGES: doctorImagesHtml(d),
    BIO: d.bio,
  });
}

// ---- staff -------------------------------------------------------------------------------------------------

type Staff = { name: string; imageSrc?: string; bio: string };

export function staffPageHtml(template: string, s: Staff) {
  const img = s.imageSrc ? `<img alt="" class="image-fluid" loading="lazy" src="${escapeHtml(s.imageSrc)}"/>` : "";
  return fill(template, { NAME: escapeHtml(s.name), IMAGE: img, BIO: s.bio });
}

// ---- when to see a vet ---------------------------------------------------------------------------------------

type Visit = { h1: string; pageCoverSrc?: string; imageSrc?: string; imageSrcset?: string; body: string };

export function visitPageHtml(template: string, v: Visit) {
  const cover = v.pageCoverSrc
    ? `<img alt="" class="page-header-background-image" loading="lazy" src="${escapeHtml(v.pageCoverSrc)}"/>`
    : "";
  const srcset = v.imageSrcset ? ` srcset="${escapeHtml(v.imageSrcset)}"` : "";
  const img = v.imageSrc
    ? `<img alt="" class="blog-main-image when-to-see-a-vet" loading="lazy" sizes="100vw" src="${escapeHtml(v.imageSrc)}"${srcset}/>`
    : "";
  return fill(template, { H1: escapeHtml(v.h1), COVER: cover, BODY: v.body, IMAGE: img });
}

// ---- practice information -------------------------------------------------------------------------------------

type Practice = {
  phone: string;
  callTrackingNumber: string;
  address: string;
  addressLine2?: string;
  addressLink: string;
  hoursHtml: string;
  mapEmbedLink: string;
};

/** The icon-font glyph the live site prints inside each social icon (the same glyphs as the header and footer). */
const SOCIAL_GLYPH: Record<string, string> = { google: "", facebook: "", instagram: "" };

/** The "Follow Us" links of the practice page: one per live social link, in the live order. */
export function socialItemsHtml(links: { link?: string; icon?: string }[]) {
  return links
    .filter((l): l is { link: string; icon?: string } => Boolean(l.link))
    .map(
      (l) =>
        `<div class="w-dyn-item" role="listitem"><a class="social-icon-link large w-inline-block" href="${escapeHtml(l.link)}" rel="me nofollow" target="_blank"><div class="social-icon ci-font">${SOCIAL_GLYPH[l.icon ?? ""] ?? ""}</div></a></div>`
    )
    .join("");
}

export function practicePageHtml(template: string, p: Practice, socials: { link?: string; icon?: string }[]) {
  return fill(template, {
    CALL_TRACKING: (toTelHref(p.callTrackingNumber) ?? "").replace(/^tel:/, ""),
    PHONE: escapeHtml(p.phone),
    ADDRESS_LINK: escapeHtml(p.addressLink),
    ADDRESS1: escapeHtml(p.address),
    ADDRESS2: escapeHtml(p.addressLine2 ?? ""),
    HOURS: p.hoursHtml,
    SOCIAL: socialItemsHtml(socials),
    MAP: escapeHtml(p.mapEmbedLink),
  });
}
