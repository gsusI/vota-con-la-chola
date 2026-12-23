import AccountabilityPageClient from "../AccountabilityPageClient";
import { routeMetadata } from "../../routeSeo";

export const metadata = routeMetadata("/parliamentary-accountability/coalitions/");

export default function ParliamentaryAccountabilityCoalitionsPage() {
  return <AccountabilityPageClient view="coalitions" />;
}
