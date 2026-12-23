import "./globals.css";
import Breadcrumbs from "./components/Breadcrumbs";
import SiteNav from "./components/SiteNav";
import { Suspense } from "react";
import { SITE_ORIGIN, resolveBasePath, siteCardImage } from "./path-utils.mjs";

const basePath = resolveBasePath();

// Site-wide share defaults; pages with their own openGraph/twitter replace these objects wholesale.
export const metadata = {
  metadataBase: new URL(SITE_ORIGIN),
  title: "Vota Con La Chola",
  description:
    "Votos, contratos, sueldos y cuentas públicas de España, con la fuente oficial de cada dato.",
  icons: {
    icon: `${basePath}/favicon.svg`,
  },
  openGraph: { type: "website", siteName: "Vota Con La Chola", locale: "es_ES", images: [siteCardImage()] },
  twitter: { card: "summary_large_image", images: [siteCardImage().url] },
};

export default function RootLayout({ children }) {
  return (
    <html lang="es">
      <body>
        <SiteNav />
        <Suspense fallback={null}>
          <Breadcrumbs />
        </Suspense>
        {children}
      </body>
    </html>
  );
}
