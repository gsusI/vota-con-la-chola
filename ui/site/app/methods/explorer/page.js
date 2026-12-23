import LegacyFrame from "../../legacy-frame";
import { routeMetadata } from "../../routeSeo";

export const metadata = routeMetadata("/methods/explorer/");

export default function MethodsExplorerPage() {
  return <LegacyFrame legacyPath="/legacy/explorer/" title="Explorador SQL" />;
}
