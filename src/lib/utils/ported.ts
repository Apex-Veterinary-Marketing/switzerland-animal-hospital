// Helpers for the markup ported from the live Webflow site.

/**
 * Route path for a request pathname. Pages are built with build.format 'file'
 * (blog/post.html), so Astro can report "/blog/post.html"; the live URL is
 * "/blog/post" (trailingSlash 'never'). Use this everywhere a pathname is compared.
 */
export function pagePath(pathname: string) {
  return pathname.replace(/\/index\.html$/, "/").replace(/\.html$/, "").replace(/\/+$/, "") || "/";
}

/**
 * Webflow marks every link that points at the page being viewed with
 * `aria-current="page"` and the class `w--current`. The ported header/footer
 * come from one saved page, so clear its marks and set them for `pathname`.
 */
export function markCurrent(html: string, pathname: string) {
  const here = pathname.replace(/\/+$/, "") || "/";
  return html
    .replace(/ aria-current="page"/g, "")
    .replace(/ w--current/g, "")
    .replace(/<a ([^>]*?)href="([^"]*)"([^>]*?)>/g, (tag, before, href, after) => {
      const target = href.replace(/^https?:\/\/(www\.)?switzerlandanimalhospital.com/, "").replace(/\/+$/, "") || "/";
      if (target !== here) return tag;
      const withClass = /class="/.test(before + after)
        ? tag.replace(/class="([^"]*)"/, 'class="$1 w--current"')
        : tag;
      return withClass.replace(`href="${href}"`, `href="${href}" aria-current="page"`);
    });
}

/**
 * The ported header keeps the live markup, which has no script hooks. This adds
 * the data-* hooks WebflowInteractions.astro reads (the same ones the V2.5 reference
 * Header.astro carries): the header scroll colour, the menu, dropdowns and sub-menus.
 */
export function hookNav(html: string, home = false, staticHeader = false) {
  // staticHeader: the live practice-information header never runs its IX2 scroll interaction
  // (no IX2 instances on that page), so it stays in its top state at every scroll position.
  const attrs = [home ? 'data-home-header' : '', staticHeader ? 'data-header-static' : ''].filter(Boolean).join(' ');
  return html
    .replace('<div class="header">', `<div class="header" data-header${attrs ? ' ' + attrs : ''}>`)
    .replace(/<div class="navbar w-nav"/, '<div class="navbar w-nav" data-navbar')
    .replace(/class="menu-button w-nav-button"/, 'class="menu-button w-nav-button" role="button" tabindex="0" data-menu-toggle aria-label="menu" aria-expanded="false"')
    .replace(/<nav class="nav-menu w-nav-menu"/, '<nav class="nav-menu w-nav-menu" data-nav-menu')
    .replace(/(<div class="line-animation-block")/g, '$1 data-nav-item')
    .replace(/(<div class="dropdown-wrapper[^"]*w-dropdown")/g, '$1 data-dropdown')
    .replace(/(<div class="nav-link dropdown-nav-link w-dropdown-toggle")/g, '$1 data-dropdown-toggle')
    .replace(/(<div class="dropdown-l2-wrapper w-dropdown")/g, '$1 data-submenu')
    .replace(/(<div class="dropdown-link dropdown-l2-link w-dropdown-toggle")/g, '$1 data-submenu-toggle');
}
