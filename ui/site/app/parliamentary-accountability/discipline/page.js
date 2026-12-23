import AccountabilityPageClient from "../AccountabilityPageClient";
import { routeMetadata } from "../../routeSeo";

export const metadata = routeMetadata("/parliamentary-accountability/discipline/");

export default function ParliamentaryAccountabilityDisciplinePage() {
  return <AccountabilityPageClient view="discipline" />;
}
