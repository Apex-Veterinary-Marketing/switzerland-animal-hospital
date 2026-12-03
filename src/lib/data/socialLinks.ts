import { getCollection } from "astro:content";

/** Live social/profile links (non-draft, with a link), in the live order. Feeds the practice page and JSON-LD sameAs. */
export async function getAllSocialLinks() {
  const links = await getCollection("socialLinks", (s) => !s.data.draft && !!s.data.link);
  return links.sort((a, b) => (a.data.order ?? 0) - (b.data.order ?? 0));
}
