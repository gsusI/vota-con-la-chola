import {
  buildVoteExplainerHref,
  formatVoteDate,
  loadVoteExplainerManifest,
  voteSubject,
  withBasePath,
} from "./pageData.mjs";
import { routeMetadata } from "../routeSeo";

export const metadata = routeMetadata("/vote-explainer/");

export default function VoteExplainerIndexPage() {
  const manifest = loadVoteExplainerManifest();
  const repeats = new Map();
  for (const vote of manifest.votes || []) repeats.set(vote.headline, (repeats.get(vote.headline) || 0) + 1);
  // One card per text: amendments to one bill share a headline and would fill the page.
  const seen = new Set();
  const votes = (manifest.votes || []).filter((vote) => !seen.has(vote.headline) && seen.add(vote.headline));

  return (
    <main className="shell">
      <section className="hero card explainerHero">
        <p className="eyebrow">Votaciones explicadas</p>
        <h1>Votaciones del Congreso explicadas</h1>
        <p className="sub">
          Qué se votaba, con qué resultado, qué votó cada grupo y dónde está la fuente oficial, votación a votación. Son {manifest.votes?.length || 0} votaciones del Pleno; para las decisiones de toda la legislatura, mira <a href={withBasePath("/citizen/vota/votacion/")}>qué votó cada partido</a>.
        </p>
      </section>

      <section className="card block">
        <div className="blockHead">
          <h2>Votaciones por texto</h2>
        </div>
        {votes.length ? (
          <ul className="voteIndexList">
            {votes.map((vote) => (
              <li key={vote.public_vote_id}>
                <a href={buildVoteExplainerHref(vote.public_vote_id)}>{voteSubject(vote.headline || vote.vote_event_id)}</a>
                <span className="sub">
                  {formatVoteDate(vote.vote_date)} · {String(vote.result_label || vote.summary_text || "").replace(" en esta votacion", "")}
                  {repeats.get(vote.headline) > 1 ? ` · ${repeats.get(vote.headline)} votaciones sobre este texto` : ""}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="sub">Todavía no hay votaciones publicadas.</p>
        )}
      </section>
    </main>
  );
}
