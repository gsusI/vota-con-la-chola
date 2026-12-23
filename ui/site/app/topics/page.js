import SectionHub from "../components/SectionHub";
import { routeMetadata } from "../routeSeo";

export const metadata = routeMetadata("/topics/");

export default function TopicsHubPage() {
  return <SectionHub sectionId="topics" />;
}
