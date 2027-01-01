// Records what the browser's design-document parser makes of each sample, as the answer sheet for
// design_it/design_document. tools/golden/README.md says how to run it.
import { writeFileSync } from "node:fs";
import { it } from "vitest";
import { checkConsistency } from "@/designDoc/consistency";
import { extractFinalDiagram } from "@/designDoc/finalSection";
import { parseDesignDoc } from "@/designDoc/parse";
import type { ParsedGraph } from "@/designDoc/parse";

const F = "```";

// A fixed text rather than a real case, so editing a case never changes these answers.
const PROBLEM = `# Community Room Booking

Every booking is written in one paper book. The centre keeps getting double bookings: two groups turn up for the same room.

Many regulars are elderly, and some of them don't have smartphones.
Some notes never make it into the book. Mei said "please   write it down" twice.

- The centre takes about 30 bookings a week.
- The café on level 2 is run by 陈女士.
`;

const SOUND = `## Requirements
- **R1** No double bookings — [Problem](#cs "The centre keeps getting double bookings")
- **R2** About 30 bookings a week — [Problem](#cs "The centre takes about 30 bookings a week.")
- **R3** Bookers without a smartphone must be able to book — [Problem](#cs "some of them don't have smartphones")
- **R4** Every phone booking reaches the record — [Problem](#cs "Some notes never make it into the book.")

## Decisions
- **D1** One shared online calendar is the only record
  - Because: [R1](#R1), [R4](#R4)
  - Instead of: keep the paper book and add a phone log
  - Trade-off: staff need to be online to book
  ${F}mermaid
  flowchart TD
    Calendar[("Shared booking calendar [datastore]")]
  ${F}
- **D2** Staff enter phone bookings while the booker is still there
  - Because: [R3](#R3), [R4](#R4)
  - Instead of: let bookers book online themselves
  - Trade-off: calls take a little longer
  ${F}mermaid
  flowchart TD
    Resident["Resident [person]"] -->|"calls or walks in"| Staff["Front-desk staff [person]"]
    Staff -->|"enters booking"| Desk["Desk computer [system]"]
    Desk -->|"saves booking"| Calendar[("Shared booking calendar [datastore]")]
  ${F}
`;

const SOUND_FINAL = `flowchart TD
  Resident["Resident [person]"] -->|"calls or walks in"| Staff["Front-desk staff [person]"]
  Staff -->|"enters booking"| Desk["Desk computer [system]"]
  Desk -->|"saves booking"| Calendar[("Shared booking calendar [datastore]")]`;

const INLINE = `## Requirements
- **R1** No double bookings — [Problem](#cs "double bookings")
- **R2** Small volume

## Decisions
- **D1** One shared calendar — because [R1](#R1), [R2](#R2). Trade-off: staff need to be online.
  ${F}mermaid
  flowchart TD
    Resident["Resident (actor)"] --> Calendar[("Shared calendar")]
  ${F}
- **D2** Use a hosted calendar — BECAUSE [R2](#R2). Instead of: a custom app. Tradeoff: fewer features.
- **D3** Text people — because it is cheap. Trade-off: .
`;

const graph = (...lines: string[]) => ["flowchart TD", ...lines].join("\n");
const oneDecision = (...lines: string[]) => ["## Decisions", "- **D1** A choice", ...lines].join("\n");

/** `finalDiagram` is appended as the document's own "## Final diagram" section. */
const SAMPLES: { name: string; markdown: string; finalDiagram?: string }[] = [
  { name: "sound design", markdown: SOUND, finalDiagram: SOUND_FINAL },
  { name: "older one-line decisions", markdown: INLINE, finalDiagram: 'flowchart TD\n  Resident["Resident (actor)"] --> Calendar[("Shared calendar")]' },
  { name: "empty document", markdown: "" },
  {
    name: "untouched template",
    markdown: `## Requirements\n- **R1**\n\n## Decisions\n- **D1**\n  - Because: [R1](#R1)\n  - Instead of:\n  - Trade-off:\n  ${F}mermaid\n  flowchart TD\n  ${F}\n\n## Final diagram\n${F}mermaid\nflowchart TD\n${F}\n`,
  },
  {
    name: "citations of every kind",
    markdown: [
      '- **R1** Exact — [Problem](#cs "Every booking is written in one paper book.")',
      '- **R2** Case and spacing differ — [Problem](#cs "MANY   regulars are ELDERLY")',
      '- **R3** Across a line break — [Problem](#cs "smartphones. Some notes")',
      '- **R4** Invented — [Problem](#cs "we are fully booked every day")',
      '- **R5** Empty — [Problem](#cs "") and blank [Problem](#cs "   ")',
      '- **R6** Two — [A](#cs "double bookings") and [B](#cs "nope")',
      '- **R7** Escaped — [Problem](#cs "Mei said \\"please write it down\\" twice")',
      '- **R8** Curly quotes — [Problem](#cs "some of them don’t have smartphones")',
      '- **R9** Unquoted [Problem](#cs) and other link [Site](https://example.com "double bookings")',
      '- **R10** Names — [Problem](#cs "The café on level 2 is run by 陈女士.")',
      '- **R11** Chat link [Chat #2](#chat-msg-2 "double bookings")',
    ].join("\n"),
    finalDiagram: "flowchart TD",
  },
  {
    name: "other bullets, numbering and wrapped text",
    markdown: [
      "# Title",
      "* **R1** star bullet",
      "+ **R2** plus bullet",
      "  continues here",
      "\tand with a tab",
      "  1. numbered sub item",
      "  * starred sub item",
      "- **R3**no space after",
      "-  **R4** two spaces before",
      "- not an item",
      "  belongs to nothing",
      "- **R5** ends at a paragraph",
      "A paragraph.",
      "  indented but detached",
      "- **r6** lower case is not an item",
      "- **A1** unknown kind",
      "1. **R7** numbered is not an item",
      "- **R8** ends at a heading",
      "### Sub heading",
      "  detached again",
      "- **R8** repeated id",
    ].join("\n"),
    finalDiagram: "flowchart TD",
  },
  {
    name: "labelled fields in odd forms",
    markdown: [
      "- **D1** Any order",
      "  - TRADE-OFF: cost: and more",
      "  - because : [R2](#R2), [R1](#R1), [R2](#R2)",
      "  - Instead  of: double space",
      "  - Instead of: first",
      "  - Instead of: second is ignored",
      "- **D2** Tradeoff spelling",
      "  1. tradeoff: numbered field",
      "- **D3** Because without links",
      "  - Because: the centre is busy",
      "- **D4** Link outside the field [R9](#R9)",
      "  - Trade-off: none",
      "- **D5** Empty fields",
      "  - Because:",
      "  - Instead of:",
      "  - Trade-off:",
      "- **D6** no fields at all, mentions R1",
    ].join("\n"),
    finalDiagram: "flowchart TD",
  },
  {
    name: "unclosed code block hides what follows",
    markdown: `- **R1** seen\n- **D1** One calendar — because [R1](#R1)\n  ${F}mermaid\n  flowchart LR\n    Desk --> Calendar\n\n- **R2** hidden`,
    finalDiagram: "flowchart LR\n  Desk --> Calendar",
  },
  {
    name: "code blocks that are not the sketch",
    markdown: oneDecision(
      `  ${F}json`, '  {"a": 1}', `  ${F}`,
      `  ${F}Mermaid`, "  flowchart TD", "      Deep --> Nested", "  ", `  ${F}`,
      `  ${F}mermaid`, "  flowchart TD", "    Second --> Ignored", `  ${F}`,
      "- **R1** a requirement", `  ${F}mermaid`, "  flowchart TD", "    Not --> Used", `  ${F}`,
    ),
    finalDiagram: graph("  Deep --> Nested"),
  },
  {
    name: "sketch with tabs and uneven indents",
    markdown: oneDecision(`\t${F}mermaid`, "\tflowchart TD", "  A --> B", "\t\tB --> C", `\t${F}`),
    finalDiagram: graph("A --> B", "B --> C"),
  },
  {
    name: "sketch with a broken line",
    markdown: oneDecision(`  ${F}mermaid`, "  flowchart TD", "    A --> B", "    B -->", "    C --> D", `  ${F}`),
    finalDiagram: graph("A --> B"),
  },
  {
    name: "every box shape",
    markdown: "",
    finalDiagram: graph(
      "a[Square]", "b(Round)", "c{Choice}", "d((Circle))", "e(((Double)))", "f([Stadium])", "g[[Sub]]",
      "h[(Store)]", "i[/Lean/]", "j[\\Back\\]", "k{{Hex}}", "l>Flag]", 'm["Quoted ] bracket"  ]', "n[]", 'o[""]', "p:::big", "q[Styled]:::big-1",
    ),
  },
  {
    name: "every arrow",
    markdown: "",
    finalDiagram: graph(
      "a --> b", "b ---> c", "c --- d", "d ==> e", "e === f", "f -.-> g", "g -.- h", "h --o i", "i --x j", "j <--> k",
      "a -- text --> b", 'a -- "quoted text" --> c', "a == thick ==> d", "a -. dotted .-> e",
      "a -->|piped| f", 'a -->|"quoted pipe"| g', "a -->| | h", "a-->b-->c", "a & b --> c & d", "a--text-->b2",
    ),
  },
  {
    name: "node types",
    markdown: "",
    finalDiagram: graph(
      'a["User"]', 'b["User [person]"]', 'c["API [System]"]', 'd[("DB [external]")]', 'e[("DB")]',
      'f["Clerk (actor)"]', 'g["Clerk (Actor) [system]"]', 'h["Box [unknown]"]', 'i["[container] first"]', 'j["Spaced [container]  "]',
    ),
  },
  {
    name: "comments, separators and ignored statements",
    markdown: "",
    finalDiagram: [
      "", "%% before the header", "graph LR;", "  A --> B; B --> C;", '  C["50%% off; really"] --> D %% trailing',
      "subgraph one", "  direction TB", "  E --> F", "end", "classDef big fill:#fff", "class A big", "style A fill:#fff",
      "linkStyle 0 stroke:#000", "click A href", "accTitle: x", "endpoint --> A", "  ;;",
    ].join("\n"),
  },
  { name: "a later label wins and keeps its place", markdown: "", finalDiagram: graph("A --> B", 'A["Alpha [system]"]', "A", 'A["Again"]', "B --> B") },
  { name: "not a flowchart", markdown: "", finalDiagram: "sequenceDiagram\n  A->>B: hi" },
  { name: "header in other forms", markdown: "", finalDiagram: "FLOWCHART\n  A --> B" },
  { name: "header with text after it", markdown: "", finalDiagram: "flowchart TD A --> B" },
  { name: "box never closed", markdown: "", finalDiagram: graph("A --> B", "C[open") },
  { name: "quote never closed", markdown: "", finalDiagram: graph('A["open') },
  { name: "quoted box never closed", markdown: "", finalDiagram: graph('A["label" x]') },
  { name: "unreadable statement", markdown: "", finalDiagram: graph("A --> B", "- what", "C --> D") },
  { name: "unreadable text after a box", markdown: "", finalDiagram: graph("A --> B extra") },
  { name: "type tag in an unquoted box", markdown: "", finalDiagram: graph("a[User [person]]") },
  { name: "box names outside ASCII", markdown: "", finalDiagram: graph('Café["Café"]') },
  { name: "labels outside ASCII", markdown: "- **R1** 陈女士 needs a café 😀 record", finalDiagram: graph('A["陈女士 😀 [person]"] -->|"téléphone"| B["Café"]') },
  {
    name: "sketches that disagree with the final diagram",
    markdown: [
      "- **D1** In both", `  ${F}mermaid`, "  flowchart TD", '    Staff["Staff [person]"] --> Desk', `  ${F}`,
      "- **D2** Box missing from the final", `  ${F}mermaid`, "  flowchart TD", "    Desk --> Queue", "    Desk --> Queue", `  ${F}`,
      "- **D3** Arrow reversed", `  ${F}mermaid`, "  flowchart TD", "    Calendar --> Desk", `  ${F}`,
      "- **D4** Broken sketch is not compared", `  ${F}mermaid`, "  flowchart TD", "    Printer -->", `  ${F}`,
      "- **D5** No sketch",
    ].join("\n"),
    finalDiagram: graph('Staff["Staff [person]"] --> Desk', "Desk --> Calendar", "Calendar --> Printer", "Calendar --> Printer", 'Auditor["Auditor [person]"] --> Printer'),
  },
  {
    name: "two decisions with the same number",
    markdown: ["- **D1** Fits", `  ${F}mermaid`, "  flowchart TD", "    A --> B", `  ${F}`, "- **D1** Does not", `  ${F}mermaid`, "  flowchart TD", "    B --> C", `  ${F}`].join("\n"),
    finalDiagram: graph("A --> B"),
  },
  {
    name: "broken final diagram is not compared",
    markdown: oneDecision(`  ${F}mermaid`, "  flowchart TD", "    A --> B", `  ${F}`),
    finalDiagram: graph("A --> B", "B -->"),
  },
  { name: "final heading without a block", markdown: "- **R1** x\n\n##   FINAL diagram  \nComing soon\n### Notes\n" + `${F}mermaid\nflowchart TD\n  A --> B\n${F}` },
  { name: "final block is not the first one under its heading", markdown: `## Final diagram\n${F}json\n{}\n${F}\n  ${F} MERMAID\n  flowchart TD\n A --> B\n  ${F}\n\n## Final diagram\n${F}mermaid\nflowchart TD\n  Z\n${F}` },
  { name: "final block never closed", markdown: `- **R1** x\n\n## Final diagram\n${F}mermaid\nflowchart TD\n  A --> B\n` },
  { name: "sketch never closed before the final diagram", markdown: oneDecision(`  ${F}mermaid`, "  flowchart TD", "    A --> B", ""), finalDiagram: graph("A --> B") },
  { name: "no-break spaces", markdown: "-\u00a0**R1**\u00a0Text\u00a0\n- **D1** A choice\n\u00a0\u00a0- Because:\u00a0[R1](#R1)", finalDiagram: "flowchart TD\n\u00a0\u00a0A\u00a0-->\u00a0B" },
];

const diagram = (parsed: ParsedGraph) => ({
  nodes: parsed.nodes.map(({ id, label, type }) => ({ id, label, type })),
  edges: parsed.edges.map(({ from, to, label }) => ({ source: from, target: to, label: label ?? null })),
  parse_error: parsed.parseError ?? null,
});

const pair = ({ from, to }: { from: string; to: string }) => [from, to];

it("captures", () => {
  const samples = SAMPLES.map((sample) => {
    const markdown =
      sample.finalDiagram === undefined
        ? sample.markdown
        : `${sample.markdown}\n\n## Final diagram\n${F}mermaid\n${sample.finalDiagram}\n${F}\n`;
    const doc = parseDesignDoc(markdown, extractFinalDiagram(markdown), PROBLEM, []);
    const consistency = checkConsistency(doc);
    return {
      name: sample.name,
      markdown,
      expected: {
        requirements: doc.requirements.map(({ id, text, citations }) => ({
          id,
          text,
          citations: citations.filter(({ source }) => source === "brief").map(({ excerpt, valid }) => ({ excerpt, valid })),
        })),
        decisions: doc.decisions.map((decision) => ({
          id: decision.id,
          text: decision.text,
          title: decision.title,
          because: decision.because,
          instead_of: decision.insteadOf,
          trade_off: decision.tradeOff,
          sketch_code: decision.sketchCode,
          sketch: decision.sketch && diagram(decision.sketch),
        })),
        final: diagram(doc.final),
        consistency: {
          inconsistent_decisions: consistency.inconsistentDecisions,
          unjustified_nodes: consistency.unjustifiedNodes,
          unexplained_edges: consistency.unexplainedEdges.map(pair),
        },
      },
    };
  });
  writeFileSync(process.env.GOLDEN_OUT!, `${JSON.stringify({ problem: PROBLEM, samples }, null, 2)}\n`);
});
