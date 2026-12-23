import AccountabilityPageClient from "../AccountabilityPageClient";
import { routeMetadata } from "../../routeSeo";

export const metadata = routeMetadata("/parliamentary-accountability/attendance/");

export default function ParliamentaryAccountabilityAttendancePage() {
  return <AccountabilityPageClient view="attendance" />;
}
