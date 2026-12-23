import fs from "node:fs";
import path from "node:path";
import { SITE_ORIGIN, absoluteSiteUrl, resolveBasePath, siteCardImage, withBasePath } from "../path-utils.mjs";

export const DEFAULT_SITE_ORIGIN = SITE_ORIGIN;
export { absoluteSiteUrl, resolveBasePath, siteCardImage, withBasePath };

function resolveDataDir() {
  return path.resolve(process.cwd(), "public", "vote-explainer", "data");
}

function readJsonIfExists(filePath) {
  if (!fs.existsSync(filePath)) {
    return null;
  }
  return JSON.parse(fs.readFileSync(filePath, "utf-8"));
}

export function loadVoteExplainerManifest() {
  const payload = readJsonIfExists(path.join(resolveDataDir(), "manifest.json"));
  if (!payload || !Array.isArray(payload.votes)) {
    return { meta: { total_votes: 0, demo_public_vote_id: "" }, votes: [] };
  }
  return payload;
}

export function loadVoteExplainerPayload(publicVoteId) {
  const safeId = String(publicVoteId || "").trim();
  if (!safeId) {
    return null;
  }
  return readJsonIfExists(path.join(resolveDataDir(), `${safeId}.json`));
}

export function buildVoteExplainerHref(publicVoteId) {
  return withBasePath(`/vote-explainer/${encodeURIComponent(String(publicVoteId || ""))}/`);
}

export function formatInt(value) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || parsed < 0) {
    return "0";
  }
  return parsed.toLocaleString("es-ES");
}

export function formatVoteDate(value) {
  const raw = String(value || "").trim();
  if (!raw) {
    return "sin fecha";
  }
  const parsed = new Date(`${raw}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) {
    return raw;
  }
  return new Intl.DateTimeFormat("es-ES", {
    year: "numeric",
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(parsed);
}

export function caveatSeverityClass(severity) {
  if (severity === "block") {
    return "caveatBlock";
  }
  if (severity === "warn") {
    return "caveatWarn";
  }
  return "caveatInfo";
}

export function resultToneClass(status) {
  if (status === "approved" || status === "assent") {
    return "votePillApproved";
  }
  if (status === "rejected") {
    return "votePillRejected";
  }
  return "votePillNeutral";
}

export function freshnessToneClass(tier) {
  if (tier === "fresh") {
    return "votePillApproved";
  }
  if (tier === "aging" || tier === "stale") {
    return "votePillWarn";
  }
  return "votePillNeutral";
}

export function buildOfficialLinks(payload) {
  const links = [];
  const seen = new Set();
  const push = (label, url) => {
    const href = String(url || "").trim();
    if (!href || seen.has(href)) {
      return;
    }
    seen.add(href);
    links.push({ label, url: href });
  };

  const event = payload?.event || {};
  const initiative = payload?.initiative || {};
  const documents = initiative?.documents?.docs || [];

  push("Fuente oficial principal", event.primary_source_url);
  push("URL oficial del evento", event.source_url);
  push("Ficha oficial de la iniciativa", initiative.url);
  for (const doc of documents) {
    push(`Documento ${doc.kind || "oficial"}`, doc.url);
  }
  return links;
}

export function topVisibleCaveat(caveats) {
  const items = Array.isArray(caveats) ? caveats : [];
  return items.find((item) => item?.severity === "block") || items.find((item) => item?.severity === "warn") || items[0] || null;
}

export function percentWidth(value, total) {
  const parsedValue = Number(value);
  const parsedTotal = Number(total);
  if (!Number.isFinite(parsedValue) || !Number.isFinite(parsedTotal) || parsedTotal <= 0) {
    return "0%";
  }
  return `${Math.max(0, Math.min(100, (parsedValue / parsedTotal) * 100)).toFixed(2)}%`;
}

function longDate(value) {
  const parsed = new Date(`${String(value || "")}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return "";
  return new Intl.DateTimeFormat("es-ES", { year: "numeric", month: "long", day: "numeric", timeZone: "UTC" }).format(parsed);
}

function shorten(text, max) {
  const clean = String(text || "").replace(/\s+/g, " ").trim().replace(/\.$/, "");
  if (clean.length <= max) return clean;
  const cut = clean.slice(0, max);
  return `${cut.slice(0, Math.max(cut.lastIndexOf(" "), 40)).replace(/[,;:.]$/, "")}…`;
}

const GROUP_NAMES = [["Popular", "del PP"], ["Socialista", "del PSOE"], ["VOX", "de Vox"], ["Plurinacional SUMAR", "de Sumar"], ["Republicano", "de ERC"], ["Junts", "de Junts"], ["Euskal Herria Bildu", "de EH Bildu"], ["Vasco", "del PNV"], ["Mixto", "del Grupo Mixto"]];

// The subject of a vote without the parliamentary boilerplate that opens most headlines:
// "Moción consecuencia de interpelación urgente del Grupo Parlamentario X, sobre Y" -> "Moción de X: Y".
export function voteSubject(headline) {
  let text = String(headline || "").replace(/\s+/g, " ").trim().replace(/\.$/, "");
  text = text.replace(/^Votación (?:de la solicitud de avocación por el Pleno de la Cámara de la deliberación y votación final|del dictamen|de la enmienda a la totalidad de devolución) (?:del|de la|al) /, (all) =>
    all.includes("avocación") ? "Debatir en el Pleno: " : all.includes("devolución") ? "Devolver el " : "Dictamen: ");
  const match = text.match(/^(Moción consecuencia de interpelación urgente|Proposición no de Ley|Proposición de Ley) del Grupo Parlamentario (.+?)(?: en el Congreso)?(?:,| (?=para |sobre )) ?(?:sobre|relativa a|relativo a|acerca de)? ?(.+)$/);
  if (match) {
    const kind = match[1].startsWith("Moción") ? "Moción" : match[1].replace(" Ley", " ley");
    const group = GROUP_NAMES.find(([prefix]) => match[2].startsWith(prefix));
    text = `${kind} ${group ? group[1] : `del grupo ${match[2]}`}: ${match[3].replace(/^para (dar|que|ayudar|defender|la|proteger) /, (_, w) => `${w === "que" || w === "la" ? "para " : ""}${w} `)}`;
  }
  return text;
}

// What a reader sees in a search result. Dozens of votes on amendments share one headline, so only votes that are the
// single one on their text are offered to search engines; the rest stay public and linked.
export function voteExplainerSeo(payload, manifest) {
  const event = payload?.event || {};
  const totals = payload?.totals || {};
  const headline = event.headline || event.title || "Votación sin titular";
  const date = longDate(event.vote_date);
  const sameText = (manifest?.votes || []).filter((vote) => vote.headline === event.headline).length;
  const outcome = { approved: "Aprobada", rejected: "Rechazada" }[payload?.result?.status] || "Votada";
  return {
    title: `${shorten(voteSubject(headline), 82)} (${date})`,
    description: `${outcome} en el Congreso el ${date} con ${formatInt(totals.yes)} votos a favor, ${formatInt(totals.no)} en contra y ${formatInt(totals.abstain)} abstenciones. Qué votó cada grupo, con la fuente oficial.`,
    indexable: sameText <= 1,
  };
}
