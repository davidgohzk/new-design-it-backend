// Records what the browser's own review code makes of each sample from assessment_inputs.py, as the
// answer sheet for design_it/assessment/layers. tools/golden/README.md says how to run it.
// Traceability is not here: it was redesigned, so there is no old answer.
import { readFileSync, writeFileSync } from "node:fs";
import { it } from "vitest";
import type { CaseDefinition } from "@/cases";
import { extractFinalDiagram } from "@/designDoc/finalSection";
import { parseDesignDoc } from "@/designDoc/parse";
import { readSuggestions, referenceableIds } from "@/review/assemble";
import { rationaleEvidence, readIsoCritique, readRationale, readScenarioAdequacy } from "@/review/judge/summaryReview";
import { fitCodeFlags, fitEvidence, fitResults, normalizeScenarioAnswers } from "@/review/levels/fit";
import { combineJustifyRuns, justifyInputs, readJustifyRun } from "@/review/levels/justify";

/* eslint-disable @typescript-eslint/no-explicit-any */
const read = (path: string) => JSON.parse(readFileSync(path, "utf8"));
const clean = (value: unknown) => JSON.parse(JSON.stringify(value));
const STAGE: Record<string, string> = { traceability: "keep", rationale: "justify", scenario_adequacy: "fit" };
const LAYER: Record<string, string> = { keep: "traceability", justify: "rationale", fit: "scenario_adequacy" };
const toProblem = (id: string) => id.replace(/^brief(?=>|$)/, "problem");
/** The old code calls the problem "brief". */
const oldSources = (run: any[]) =>
  run.map((item) =>
    item && Array.isArray(item.quotes)
      ? { ...item, quotes: item.quotes.map((quote: any) => (quote?.source === "problem" ? { ...quote, source: "brief" } : quote)) }
      : item,
  );

it("captures", () => {
  const documents = read(process.env.GOLDEN_DOCUMENTS!);
  const input = read(process.env.GOLDEN_IN!);
  const problem: string = documents.problem;
  const markdownOf = new Map<string, string>(documents.samples.map((sample: any) => [sample.name, sample.markdown]));
  const decisions = input.case.expected_decisions.map((each: any) => ({ id: each.id, question: each.question, goodAnswerNotes: each.good_answer_notes }));
  const oldCase = {
    id: "sample",
    briefMarkdown: problem,
    facts: input.case.key_points.map((point: any) => ({ id: point.id, label: point.label })),
    expectedDecisions: decisions,
    scenarios: input.case.scenarios.map((each: any) => ({
      id: each.id, given: each.given, when: each.when, then: each.then,
      expectedDecisionKeys: each.expected_decision_ids, expectedNodeTypes: each.expected_node_types, goodAnswerNotes: "",
    })),
    rubricAnchors: input.case.rubric_anchors,
  } as unknown as CaseDefinition;

  const samples = input.samples.map((sample: any) => {
    const markdown = markdownOf.get(sample.document)!;
    const doc = parseDesignDoc(markdown, extractFinalDiagram(markdown), problem, []);
    const answers = normalizeScenarioAnswers(
      oldCase.scenarios,
      sample.answers.map((each: any) => ({
        scenarioId: each.scenario_id, pickedDecisionIds: each.decision_ids, pickedNodeIds: each.node_ids, oneLiner: each.explanation, notHandled: each.not_handled,
      })),
    );
    const { replies } = sample;
    const { send, skipped } = justifyInputs(doc);
    const sources = { doc: markdown, brief: problem, messages: [] };
    const runs = replies.rationale_runs.map((run: any[]) => readJustifyRun(oldSources(run), send, sources));
    const links = rationaleEvidence(doc);
    const known = referenceableIds(oldCase, doc);
    const point = (each: any) => ({ point: each.point, refs: each.refs, quote: each.quote ?? null });
    return {
      ...sample,
      expected: clean({
        evidence: {
          rationale: send.map((item: any) => (item.cites ? { ...item, cites: item.cites.map((cite: any) => ({ ...cite, source: "problem" })) } : item)),
          links: links.map((link) => ({ ...link, id: toProblem(link.id), from: toProblem(link.from) })),
          scenarios: fitEvidence(oldCase, answers, doc).map(({ goodAnswerNotes: _same, finalDiagram, ...rest }) => ({
            ...rest,
            finalDiagram: { ...finalDiagram, nodes: finalDiagram.nodes.map(({ id, label, type }) => ({ id, label, type })) },
          })),
        },
        rationale: combineJustifyRuns(send, runs, skipped).map((item) => ({
          item_id: item.itemId, kind: item.kind, verdict: item.verdict === "skipped_lint" ? "not_judged" : item.verdict,
          reason: item.reason ?? null, quotes: item.quotes, runs: item.runs,
        })),
        links: readRationale(replies.link_rationale.map((item: any) => (typeof item?.id === "string" ? { ...item, id: item.id.replace(/^problem>/, "brief>") } : item)), links).map((link) => ({
          id: toProblem(link.id), source: toProblem(link.from), target: link.to, verdict: link.verdict, reason: link.reason, quote: link.quote ?? null,
        })),
        pick_problems: oldCase.scenarios.map((scenario, index) => fitCodeFlags(scenario, answers[index], doc)),
        path: readScenarioAdequacy(replies.scenario_path, oldCase, answers, doc, markdown).map((each) => ({
          outcome: each.outcome,
          decision: [each.decision, each.reasons.decision], diagram: [each.diagram, each.reasons.diagram], justification: [each.justification, each.reasons.justification],
          quotes: each.quotes,
        })),
        backup: fitResults({ caseDefinition: oldCase, answers, doc, docMarkdown: markdown, judged: replies.scenario_outcome }).map((each) => ({
          outcome: each.verdict, reason: each.reason?.replace("Marked as not", "Marked not") ?? null, quotes: each.quotes ?? [],
        })),
        overall_review: readIsoCritique(replies.overall_review, known, markdown).map((each) => ({
          id: each.id, verdict: each.verdict, summary: each.summary,
          strengths: each.strengths.map(point), weaknesses: each.weaknesses.map(point), improvements: each.improvements.map(point),
        })),
        suggestions: readSuggestions(
          replies.suggestions.map((item: any) => (typeof item?.stage === "string" ? { ...item, stage: STAGE[item.stage] ?? item.stage } : item)),
          { known, labels: new Map(oldCase.facts.map((fact) => [fact.id, fact.label])), text: `${markdown} ${problem}` },
          { count: 0 },
        ).map((each) => ({ layer: LAYER[each.level], text: each.text, refs: each.refs })),
      }),
    };
  });
  writeFileSync(process.env.GOLDEN_OUT!, `${JSON.stringify({ case: input.case, samples })}\n`);
}, 60_000);
