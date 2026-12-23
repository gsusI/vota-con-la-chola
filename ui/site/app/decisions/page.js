import SectionHub from "../components/SectionHub";
import { routeMetadata } from "../routeSeo";

export const metadata = routeMetadata("/decisions/");

export default function DecisionsHubPage() {
  return <SectionHub sectionId="decisions" />;
}
