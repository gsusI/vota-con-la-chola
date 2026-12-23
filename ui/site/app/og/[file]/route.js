import { ImageResponse } from "next/og";
import cards from "../cards.json";

// 1200x630 PNG share cards, rendered once at build time: /og/site.png for pages without their own, plus one per hub and
// finding page of the light generator. ui/site/radar/cards.py writes cards.json from the pages themselves, so an image
// never says something its page does not. WhatsApp, X and Telegram ignore SVG previews.
export const dynamic = "force-static";
export const dynamicParams = false;

const INK = "#17191f";
const INK_2 = "#52514e";
const PAPER = "#f7f8f4";
const ACCENT = "#d84a32";
const TEAL = "#0f766e";
const BLUE = "#233f78";

const SITE = {
  file: "site.png",
  path: "/",
  eyebrow: "Datos públicos con su fuente",
  big: "",
  text: "Qué votaron, qué gastaron y quién responde, con la fuente oficial a un clic.",
};
const ALL = [SITE, ...cards];

export async function generateStaticParams() {
  return ALL.map(({ file }) => ({ file }));
}

function size(text, steps) {
  return steps.find(([max]) => text.length <= max)[1];
}

function Card({ path, eyebrow, big, text, items }) {
  const section = path.split("/")[1];
  return (
    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", background: PAPER, color: INK }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", background: BLUE, color: "#ffffff", borderBottom: `8px solid ${ACCENT}`, padding: "22px 64px", fontSize: 32 }}>
        <span>Vota Con La Chola</span>
        <span style={{ fontSize: 26, color: "#dbe3f3" }}>{eyebrow}</span>
      </div>
      <div style={{ display: "flex", flexDirection: "column", flex: 1, justifyContent: "center", padding: "0 64px" }}>
        {big ? <span style={{ fontSize: size(big, [[8, 190], [13, 140], [99, 104]]), lineHeight: 1.05, color: BLUE, letterSpacing: -4 }}>{big}</span> : null}
        <span style={{ fontSize: big ? size(text, [[70, 56], [110, 48], [999, 40]]) : size(text, [[52, 78], [80, 68], [110, 58], [999, 48]]), lineHeight: 1.2, marginTop: big ? 12 : 0 }}>{text}</span>
        {items ? (
          <div style={{ display: "flex", justifyContent: "space-between", marginTop: 36 }}>
            {items.map((x) => (
              <div key={x.text} style={{ display: "flex", flexDirection: "column", width: 330 }}>
                <span style={{ fontSize: 64, lineHeight: 1.05, color: BLUE }}>{x.big}</span>
                <span style={{ fontSize: 24, lineHeight: 1.25, marginTop: 6 }}>{x.text.split(". ")[0].replace(/\.$/u, "")}</span>
              </div>
            ))}
          </div>
        ) : null}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", padding: "0 64px 34px", fontSize: 28 }}>
        <span style={{ color: ACCENT }}>{`votaconlachola.org${section ? `/${section}` : ""}`}</span>
        <span style={{ color: INK_2 }}>Con la fuente oficial de cada dato</span>
      </div>
    </div>
  );
}

export async function GET(_request, { params }) {
  const { file } = await params;
  return new ImageResponse(<Card {...ALL.find((c) => c.file === file)} />, { width: 1200, height: 630 });
}
