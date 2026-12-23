import LegacyFrame from "../../legacy-frame";
import { routeMetadata } from "../../routeSeo";

export const metadata = routeMetadata("/methods/graph/");

export default function MethodsGraphPage() {
  return <LegacyFrame legacyPath="/legacy/graph/" title="Esquema y relaciones" />;
}
