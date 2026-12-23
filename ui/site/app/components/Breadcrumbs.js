"use client";

import Link from "next/link";
import { Suspense, useMemo } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { resolveBasePath, stripBasePath, withBasePath } from "../path-utils.mjs";

function normalizeSegment(value) {
  return String(value || "")
    .trim()
    .replace(/\+/g, " ");
}

function decodeLabel(value) {
  return decodeURIComponent(normalizeSegment(value))
    .replace(/[-_]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function formatBreadcrumb(segment, index, segments) {
  const map = {
    "parliamentary-accountability": "Rendición de cuentas",
    discipline: "Disciplina",
    attendance: "Asistencia",
    outcomes: "Resultados",
    coalitions: "Coaliciones",
    people: "Personas",
    xray: "Radiografía",
    party: "Partido",
    institution: "Institución",
    ambito: "Ámbito",
    territorio: "Territorio",
    cargo: "Cargo",
    "initiative-lifecycle": "Legislación",
    "initiative-id": "Iniciativa",
    "political-positions": "Posturas",
    "policy-outcomes": "Estado de resultados",
    "legal-sanctions": "Normas y sanciones",
    "obstruction-tracker": "Obstrucción de datos",
    transparency: "Transparencia",
    promises: "Promesas",
    comparisons: "Dicho frente a hecho",
    spending: "Dinero público",
    agreements: "Acuerdos y reuniones",
    geopolitics: "Geopolítica",
    indicators: "Indicadores",
    "actor-graph": "Grafo de actores",
    questions: "Preguntas",
    citizen: "Ciudadanía",
    vota: "¿Con quién coincides?",
    metodologia: "Cómo se hizo",
    leaderboards: "Clasificaciones",
    temas: "Votaciones por tema",
    diputados: "Diputados",
    explorar: "Explorar",
    partidos: "Partidos",
    votacion: "Votación",
    mapa: "Mapa de partidos",
    pregunta: "Preguntas",
    "vote-explainer": "Votaciones explicadas",
    "accountability-dossiers": "Registro de responsabilidades",
    "accountability-evidence": "Preguntas con prueba",
    "responsibility-explainer": "Casos de responsabilidad",
    "dana-valencia-2024": "DANA de Valencia de 2024",
    "cash-payment-limit-spain": "Límite de pagos en efectivo",
    actors: "Actores",
    issues: "Temas",
    topics: "Temas",
    decisions: "Decisiones",
    elecciones: "Elecciones",
    "andalucia-2026": "Andalucía 2026",
    workbench: "Tabla de trabajo",
    "elections-behavior": "Antes y después de votar",
    explorer: "Explorador",
    "explorer-sources": "Fuentes",
    "explorer-temas": "Temas y pruebas",
    "explorer-votaciones": "Votaciones",
    "explorer-politico": "Mandatos",
    graph: "Grafo",
    methods: "Datos y método",
    datasets: "Archivos",
    coverage: "Cobertura",
  };

  // Voting-aid version and share pages: /citizen/vota/v1/ and /citizen/vota/t/<statement>/.
  if (segments[index - 1] === "vota" && /^v\d+$/u.test(segment)) {
    return `Versión ${segment.slice(1)}`;
  }
  if (segments[index - 1] === "vota" && segment === "t") {
    return "Pregunta";
  }
  if (segments[index - 1] === "t" && segments[index - 2] === "vota") {
    return null;
  }

  const direct = map[segment];
  if (direct) {
    return direct;
  }

  const isDynamicId = /^\d+$/u.test(segment);
  if (isDynamicId && segments[index - 1] === "xray") {
    return `${segments[index - 2] === "initiative-lifecycle" ? "Iniciativa" : "Detalle"} ${segment}`;
  }
  if (isDynamicId && index >= 1 && segments[index - 1] === "people") {
    return `Persona ${segment}`;
  }

  return decodeLabel(segment);
}

// Folders with no page of their own: the trail jumps from their parent to the page inside.
const NO_PAGE = new Set(["pregunta"]);

/** The trail; `initiativeParam` (from ?initiative=) adds two crumbs. */
function useCrumbs(pathname, basePath, initiativeParam) {
  return useMemo(() => {
    const rawSegments = normalizeSegment(stripBasePath(pathname || "", basePath)).split("/").filter(Boolean);
    const withDynamic = [...rawSegments];

    const initiativeSegment = !withDynamic.includes("initiative-lifecycle") && initiativeParam ? "initiative" : null;
    if (initiativeSegment && !withDynamic.includes("xray")) {
      withDynamic.push(initiativeSegment);
      withDynamic.push(initiativeParam);
    }

    const out = [
      {
        href: withBasePath("/", basePath),
        label: "Inicio",
      },
    ];

    let cumulative = "";
    for (const [index, segment] of withDynamic.entries()) {
      cumulative += `/${segment}`;
      const label = formatBreadcrumb(segment, index, withDynamic);
      // null: a slug with no readable name (the page itself shows it), so the trail stops at its parent.
      if (label === null || (NO_PAGE.has(segment) && index < withDynamic.length - 1)) continue;
      out.push({
        href: withBasePath(cumulative, basePath),
        label,
      });
    }

    return out;
  }, [basePath, pathname, initiativeParam]);
}

// useSearchParams makes its Suspense boundary render client-side in the static export: the prerendered
// fallback is the same trail without the query, so the HTML ships it and the client swap shifts nothing.
function QueryAwareBreadcrumbs({ pathname, basePath }) {
  return <BreadcrumbTrail basePath={basePath} pathname={pathname} initiativeParam={useSearchParams().get("initiative")} />;
}

export default function Breadcrumbs() {
  const pathname = usePathname();
  const basePath = resolveBasePath();
  return (
    <Suspense fallback={<BreadcrumbTrail basePath={basePath} pathname={pathname} />}>
      <QueryAwareBreadcrumbs basePath={basePath} pathname={pathname} />
    </Suspense>
  );
}

function BreadcrumbTrail({ pathname, basePath, initiativeParam = null }) {
  const crumbs = useCrumbs(pathname, basePath, initiativeParam);
  if (crumbs.length <= 1) {
    return null;
  }
  // The citizen pages (voting aid included) use a narrower column; line the trail up with it.
  const narrow = /^\/citizen(\/|$)/u.test(stripBasePath(pathname || "", basePath));

  return (
    <nav className={`breadcrumbs site-breadcrumbs${narrow ? " site-breadcrumbs--narrow" : ""}`} aria-label="Miga de pan">
      <ol className="site-breadcrumbs__list">
        {crumbs.map((crumb, index) => {
          const isLast = index === crumbs.length - 1;
          return (
            <li className="site-breadcrumbs__item" key={`${crumb.href}-${index}`}>
              {isLast ? (
                <span className="site-breadcrumbs__current">{crumb.label}</span>
              ) : (
                // The home page is not a Next.js page (ui/site/radar writes it), so its link is a plain one.
                index === 0 ? <a className="site-breadcrumbs__link" href={crumb.href}>{crumb.label}</a> : <Link className="site-breadcrumbs__link" href={crumb.href}>{crumb.label}</Link>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
