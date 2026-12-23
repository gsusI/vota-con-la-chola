"use client";

import { useEffect, useRef } from "react";
import { usePathname } from "next/navigation";
import { stripBasePath, withBasePath } from "../path-utils.mjs";
import SECTIONS from "../../radar/nav.json";

const VOTING_AID_PATH = "/citizen/vota/";
// Every voting-aid page (test, versions, share pages, Explorar) already carries its own section nav.
const TEST_PAGE = /^\/citizen\/vota\//u;

// The light builder (ui/site/radar) writes the same bar on its own pages from the same nav.json.
// Plain links on purpose: the home page and most sections are not Next.js pages.
export default function SiteNav() {
  const path = stripBasePath(usePathname() || "/").replace(/\/?$/u, "/");
  const links = useRef(null);
  // On a phone the menu scrolls sideways: bring the current section into view without moving the page.
  useEffect(() => {
    const nav = links.current;
    const here = nav?.querySelector("[aria-current]");
    if (here) nav.scrollLeft = here.offsetLeft - nav.offsetLeft - (nav.clientWidth - here.offsetWidth) / 2;
  }, [path]);
  if (TEST_PAGE.test(path)) return null;
  return (
    <header className="site-nav">
      <a className="site-nav__brand" href={withBasePath("/")}>Vota Con La Chola</a>
      <nav className="site-nav__links" aria-label="Secciones" ref={links}>
        {SECTIONS.filter((section) => section.live).map(({ label, href }) => (
          <a className="site-nav__link" href={withBasePath(href)} key={href} aria-current={path.startsWith(href) ? "true" : undefined}>{label}</a>
        ))}
      </nav>
      <a className="site-nav__cta" href={withBasePath(VOTING_AID_PATH)}>¿A quién votar?</a>
    </header>
  );
}
