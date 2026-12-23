import SectionHub from "../components/SectionHub";
import { routeMetadata } from "../routeSeo";

export const metadata = routeMetadata("/outcomes/");

export default function OutcomesHubPage() {
  return <SectionHub sectionId="outcomes" />;
}
