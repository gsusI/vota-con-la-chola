import AccountabilityPageClient from "../AccountabilityPageClient";
import { routeMetadata } from "../../routeSeo";

export const metadata = routeMetadata("/parliamentary-accountability/outcomes/");

export default function ParliamentaryAccountabilityOutcomesPage() {
  return <AccountabilityPageClient view="outcomes" />;
}
