// Title, description and index policy of every route that is not a data page with its own metadata.
// One table so the copy can be read and edited together. `index: false` keeps a page public and followed but out of
// search results: audit tools, empty or sample datasets, and hubs that only list other pages.
import { pageMetadata } from "./seo";

const ROUTES = {
  "/citizen/": {
    title: "Qué defiende cada partido, tema por tema",
    description:
      "La postura de cada partido en vivienda, sanidad, empleo, campo o seguridad, sacada de sus votos y de sus intervenciones. Donde no hay datos suficientes, se dice.",
  },
  "/citizen/leaderboards/": {
    title: "Partidos por claridad de sus posturas",
    description: "Cuántas posturas claras tiene cada partido en los datos y cuántas quedan sin clasificar.",
    index: false,
  },
  "/people/": {
    title: "Directorio de cargos públicos de España",
    description:
      "Busca a un diputado, senador, alcalde o concejal y consulta qué cargos ha ocupado, en qué institución, con qué partido y en qué fechas.",
  },
  "/people/xray/": {
    title: "Cargos públicos por partido, institución y territorio",
    description: "El directorio de cargos públicos agrupado por partido, institución, ámbito, territorio y tipo de cargo.",
    index: false,
  },
  "/people/xray/party/": { title: "Cargos públicos por partido", description: "Cuántas personas con cargo público tiene cada partido en el directorio.", index: false },
  "/people/xray/institution/": { title: "Cargos públicos por institución", description: "Personas con mandato en cada institución del directorio.", index: false },
  "/people/xray/ambito/": { title: "Cargos públicos por ámbito", description: "Personas con cargo público según su ámbito: estatal, autonómico, provincial o municipal.", index: false },
  "/people/xray/territorio/": { title: "Cargos públicos por territorio", description: "Personas con cargo público en cada territorio.", index: false },
  "/people/xray/cargo/": { title: "Cargos públicos por tipo de puesto", description: "Personas del directorio según el tipo de cargo que han ocupado.", index: false },
  "/political-positions/": {
    title: "Qué postura tiene cada político en cada tema",
    description: "Posturas de cargos públicos y partidos por tema, con los votos y las intervenciones de las que salen.",
    index: false,
  },
  "/parliamentary-accountability/": {
    title: "Disciplina de voto, asistencia y alianzas en el Congreso",
    description:
      "Quién vota contra su partido, quién falta a las votaciones, qué partidos votan juntos y qué votaciones se decidieron por pocos votos.",
  },
  "/parliamentary-accountability/discipline/": {
    title: "Diputados que votan contra su partido: la disciplina de voto",
    description: "Cuántas veces se aparta cada diputado del voto de su grupo y qué partidos votan más en bloque, votación a votación.",
  },
  "/parliamentary-accountability/attendance/": {
    title: "Asistencia a las votaciones del Congreso, diputado a diputado",
    description: "En cuántas votaciones estuvo cada diputado y cada partido, y en cuántas no votó.",
  },
  "/parliamentary-accountability/coalitions/": {
    title: "Qué partidos votan juntos en el Congreso",
    description: "Con qué frecuencia coincide el voto de cada pareja de partidos, en total y por tema.",
  },
  "/parliamentary-accountability/outcomes/": {
    title: "Las votaciones más ajustadas del Congreso",
    description: "Resultado y margen de cada votación, y los partidos sin los que habría salido otra cosa.",
  },
  "/elecciones/": { title: "Elecciones: compromisos y datos con fuente oficial", description: "Seguimiento de compromisos electorales concretos con su estado y sus fuentes oficiales.", index: false },
  "/elecciones/andalucia-2026/": {
    title: "El recibo del agua en Andalucía: qué se prometió y en qué está",
    description: "Tres compromisos de investidura sobre el agua en Andalucía, su estado público y las fuentes oficiales revisadas.",
  },
  "/elecciones/andalucia-2026/workbench/": { title: "Andalucía 2026: tabla de trabajo", description: "Partidos, candidaturas y pruebas reunidas para el seguimiento de Andalucía 2026.", index: false },
  "/elections-behavior/": { title: "El voto de los partidos antes y después de unas elecciones", description: "Cambios de cohesión y de tema de cada partido alrededor de cada convocatoria.", index: false },
  "/initiative-lifecycle/": {
    title: "Cuánto tarda una iniciativa en el Congreso",
    description: "Tiempo de tramitación de las iniciativas parlamentarias, comisiones donde se acumulan y votaciones de cada una.",
  },
  "/legal-sanctions/": { title: "Normas, infracciones y sanciones", description: "Relación entre normas, tipos de infracción y sanciones publicadas.", index: false },
  "/calendario-electoral/": {
    title: "Próximas elecciones en España: calendario y fechas",
    description: "Fechas de las próximas elecciones municipales, autonómicas, generales y europeas, con la norma o la convocatoria oficial de cada una.",
  },
  "/accountability-dossiers/": { title: "Qué hizo cada partido e institución, por tema", description: "Votos, iniciativas y actos registrados de cada actor público en cada tema, con su fuente.", index: false },
  "/accountability-dossiers/actors/": { title: "Actores: qué hizo cada uno", description: "Personas, grupos, partidos y organismos con actos registrados, y los temas en que aparecen.", index: false },
  "/accountability-dossiers/issues/": { title: "Temas: quién actuó en cada uno", description: "Temas e iniciativas con los actores que intervinieron en cada uno.", index: false },
  "/accountability-evidence/": { title: "Preguntas con respuesta y prueba", description: "Preguntas concretas sobre actuaciones públicas, con su respuesta, lo que falta y la fuente.", index: false },
  "/accountability-evidence/questions/": { title: "Todas las preguntas con su prueba", description: "Lista de preguntas sobre actuaciones públicas con enlace a la prueba de cada respuesta.", index: false },
  "/explorer/": { title: "Explorador de tablas", description: "Tablas públicas del proyecto para comprobar un registro concreto.", index: false },
  "/explorer-sources/": { title: "Fuentes de datos y su estado", description: "Fuentes oficiales del proyecto, qué se ha descargado de cada una y qué falta.", index: false },
  "/explorer-temas/": { title: "Temas y pruebas", description: "Temas, posturas y pruebas del último corte publicado.", index: false },
  "/explorer-votaciones/": { title: "Votaciones y sus pruebas", description: "Votaciones con sus totales y enlace a la explicación de cada una.", index: false },
  "/explorer-politico/": { title: "Mandatos e instituciones", description: "Mandatos, instituciones, partidos y fuentes por territorio.", index: false },
  "/graph/": { title: "Grafo de la base de datos", description: "Cómo se relacionan las tablas y registros publicados.", index: false },
  "/actor-graph/": { title: "Conexiones entre cargos, partidos, instituciones y empresas", description: "Relaciones entre actores públicos sacadas de registros oficiales, con la fuente y las fechas de cada una.", index: false },
  "/methods/": { title: "Datos y método", description: "Qué cubren los datos, qué archivos se publican y cómo comprobarlos.", index: false },
  "/methods/datasets/": { title: "Archivos publicados", description: "Archivos publicados y la página donde se usa cada uno.", index: false },
  "/methods/coverage/": { title: "Cobertura de los datos", description: "Qué cubre cada fuente y qué huecos tiene.", index: false },
  "/methods/explorer/": { title: "Consulta de la base de datos", description: "Tablas, relaciones y registros para comprobar un detalle.", index: false },
  "/methods/graph/": { title: "Esquema de la base de datos", description: "Tablas publicadas y cómo se relacionan.", index: false },
  "/topics/": { title: "Temas", description: "Temas con sus votaciones, pruebas y resultados.", index: false },
  "/actors/": { title: "Personas, partidos e instituciones", description: "Acceso a las fichas de personas, partidos e instituciones.", index: false },
  "/decisions/": { title: "Decisiones", description: "Acceso a votaciones, iniciativas y disciplina parlamentaria.", index: false },
  "/outcomes/": { title: "Resultados", description: "Acceso a indicadores y a lo que se sabe de los efectos de las decisiones.", index: false },
  "/policy-outcomes/": { title: "Qué se sabe de los efectos de las políticas", description: "Estado de la evidencia que une decisiones públicas con resultados, y sus límites.", index: false },
  "/comparisons/": { title: "Dicho y hecho: compromisos frente a actos", description: "Compromisos concretos comparados con actos posteriores, con sus pruebas y sus límites.", index: false },
  "/promises/": { title: "Promesas electorales con su cita exacta", description: "Promesas de un programa electoral con la cita, la página y el documento original.", index: false },
  "/agreements/": { title: "Acuerdos del Consejo de Ministros con su texto oficial", description: "Muestra de acuerdos del Consejo de Ministros con fecha, tema y texto oficial de La Moncloa.", index: false },
  "/geopolitics/": { title: "Política exterior: tratados y su estado jurídico", description: "Muestra de acciones exteriores del Gobierno con su texto oficial y su etapa jurídica.", index: false },
  "/indicators/": { title: "PIB por habitante de España y sus revisiones", description: "PIB por habitante en paridad de compra, por territorio y año, con las revisiones de Eurostat.", index: false },
  "/transparency/": { title: "Estado de los datos de este proyecto", description: "Cuándo se actualizó cada fuente, cuáles fallan y qué versión está publicada.", index: false },
  "/obstruction-tracker/": {
    title: "Webs oficiales que bloquean el acceso a datos públicos",
    description: "Qué organismos impiden o dificultan descargar información pública, en qué dirección, desde cuándo y cómo comprobarlo.",
  },
  "/spending/": {
    title: "A quién se adjudican los contratos públicos: buscador",
    description: "Busca por organismo o proveedor en las adjudicaciones de la Plataforma de Contratación del Sector Público, abre el expediente y descarga los datos.",
  },
  "/responsibility-explainer/": {
    title: "Quién era responsable: casos públicos paso a paso",
    description: "Qué normas obligaban a actuar, quién decidió, qué se hizo y qué falta por saber en cada caso, con documentos oficiales.",
  },
  "/vote-explainer/": {
    title: "Votaciones del Congreso explicadas",
    description: "Qué se votaba, qué votó cada grupo y con qué resultado, votación a votación y con enlace a la página oficial del Congreso.",
  },
};

export function routeMetadata(path) {
  const route = ROUTES[path];
  if (!route) throw new Error(`routeSeo: no entry for ${path}`);
  return pageMetadata({
    path,
    title: route.title,
    description: route.description,
    robots: route.index === false ? { index: false, follow: true } : undefined,
  });
}
