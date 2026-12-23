import SectionHub from "../components/SectionHub";
import { routeMetadata } from "../routeSeo";

export const metadata = routeMetadata("/actors/");

export default function ActorsHubPage() {
  return <SectionHub sectionId="actors" />;
}
