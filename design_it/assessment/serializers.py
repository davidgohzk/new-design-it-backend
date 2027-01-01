from django.conf import settings
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .llm_judge.prompts import TASKS

# The saved examples are about 5,000. Reading time grows with length, so there has to be a limit.
MAX_DOCUMENT_LENGTH = 30_000


def _ids(max_length: int) -> serializers.ListField:
    return serializers.ListField(child=serializers.CharField(max_length=100), max_length=max_length)


class AnswerSerializer(serializers.Serializer):
    scenarioId = serializers.CharField(max_length=100)
    decisionIds = _ids(50)
    nodeIds = _ids(100)
    explanation = serializers.CharField(max_length=300, allow_blank=True, trim_whitespace=False)
    notHandled = serializers.BooleanField(default=False)


class SubmissionSerializer(serializers.Serializer):
    caseId = serializers.CharField(max_length=100)
    document = serializers.CharField(max_length=MAX_DOCUMENT_LENGTH, allow_blank=True, trim_whitespace=False)
    answers = AnswerSerializer(many=True, max_length=50)


class KeyPointSerializer(serializers.Serializer):
    id = serializers.CharField(source="key_point_id")
    label = serializers.CharField()
    state = serializers.ChoiceField(["missed", "unused", "not_drawn", "carried_through"])
    requirementIds = serializers.ListField(source="requirement_ids", child=serializers.CharField())
    decisionIds = serializers.ListField(source="decision_ids", child=serializers.CharField())


class TraceabilitySerializer(serializers.Serializer):
    keyPoints = KeyPointSerializer(source="key_points", many=True)
    uncitedRequirements = serializers.ListField(source="uncited_requirements", child=serializers.CharField())
    unsupportedDecisions = serializers.ListField(source="unsupported_decisions", child=serializers.CharField())
    unjustifiedNodes = serializers.ListField(source="unjustified_nodes", child=serializers.CharField())
    unexplainedEdges = serializers.SerializerMethodField()

    def get_unexplainedEdges(self, trace) -> list[dict[str, str]]:  # noqa: N802
        return [{"source": source, "target": target} for source, target in trace.unexplained_edges]


VERDICTS = ["sound", "weak", "unsound", "uncertain"]
RATIONALE_VERDICTS = [*VERDICTS, "not_judged"]
REVIEW_VERDICTS = ["strong", "adequate", "weak", "not_addressed"]
OUTCOMES = ["handled", "partly", "not_handled", "uncertain"]
JUDGES = [task.name for task in TASKS]
CHECKS = ["traceability", *JUDGES]


class RationaleSerializer(serializers.Serializer):
    itemId = serializers.CharField(source="item_id")
    kind = serializers.ChoiceField(["requirement", "decision", "sketch"])
    verdict = serializers.ChoiceField(RATIONALE_VERDICTS)
    reason = serializers.CharField(allow_null=True)
    quotes = serializers.ListField(child=serializers.CharField())
    runs = serializers.ListField(child=serializers.ChoiceField(VERDICTS))


class LinkSerializer(serializers.Serializer):
    id = serializers.CharField()
    source = serializers.CharField()
    target = serializers.CharField()
    verdict = serializers.ChoiceField(VERDICTS)
    reason = serializers.CharField()
    quote = serializers.CharField(allow_null=True)


class PathPartSerializer(serializers.Serializer):
    verdict = serializers.ChoiceField(VERDICTS)
    reason = serializers.CharField()


class PathSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(OUTCOMES)
    decision = PathPartSerializer()
    diagram = PathPartSerializer()
    justification = PathPartSerializer()
    quotes = serializers.ListField(child=serializers.CharField())


class BackupSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(OUTCOMES)
    reason = serializers.CharField(allow_null=True)
    quotes = serializers.ListField(child=serializers.CharField())


class ScenarioResultSerializer(serializers.Serializer):
    scenarioId = serializers.CharField(source="answer.scenario_id")
    outcome = serializers.ChoiceField(OUTCOMES)
    pickProblems = serializers.SerializerMethodField()
    path = PathSerializer(allow_null=True)
    backup = BackupSerializer(allow_null=True)

    def get_pickProblems(self, result) -> list[str]:  # noqa: N802
        return [problem.message for problem in result.pick_problems]


class ReviewPointSerializer(serializers.Serializer):
    point = serializers.CharField()
    refs = serializers.ListField(child=serializers.CharField())
    quote = serializers.CharField(allow_null=True)


class CharacteristicSerializer(serializers.Serializer):
    id = serializers.CharField()
    label = serializers.CharField()
    verdict = serializers.ChoiceField(REVIEW_VERDICTS)
    summary = serializers.CharField()
    strengths = ReviewPointSerializer(many=True)
    weaknesses = ReviewPointSerializer(many=True)
    improvements = ReviewPointSerializer(many=True)


class SuggestionSerializer(serializers.Serializer):
    layer = serializers.ChoiceField(["traceability", "rationale", "scenario_adequacy"])
    text = serializers.CharField()
    refs = serializers.ListField(child=serializers.CharField())


class KeyPointAnswerSerializer(serializers.Serializer):
    id = serializers.CharField()
    passages = serializers.ListField(child=serializers.CharField())


class GoodAnswerSerializer(serializers.Serializer):
    scenarioId = serializers.CharField()
    question = serializers.CharField()
    notes = serializers.CharField()


class ResultSerializer(serializers.Serializer):
    """Sent only after the engineer submits, so unlike the case endpoints it may show the answers, unless
    SHOW_ANSWERS is off.
    """

    caseId = serializers.CharField(source="submission.case.id")
    assessedAt = serializers.DateTimeField(source="assessed_at")
    models = serializers.ListField(child=serializers.CharField())
    promptVersions = serializers.DictField(source="prompt_versions", child=serializers.CharField())
    failedChecks = serializers.ListField(source="failed_checks", child=serializers.ChoiceField(JUDGES))
    traceability = TraceabilitySerializer(source="assessment.traceability")
    rationale = RationaleSerializer(source="assessment.rationale", many=True)
    links = LinkSerializer(source="assessment.links", many=True, allow_null=True)
    scenarios = ScenarioResultSerializer(source="assessment.scenarios", many=True)
    overallReview = CharacteristicSerializer(source="assessment.overall_review", many=True, allow_null=True)
    suggestions = SuggestionSerializer(source="assessment.suggestions", many=True)
    discardedQuotes = serializers.IntegerField(source="assessment.discarded_quotes")
    keyPointPassages = serializers.SerializerMethodField()
    goodAnswers = serializers.SerializerMethodField()

    @extend_schema_field(KeyPointAnswerSerializer(many=True))
    def get_keyPointPassages(self, completed):  # noqa: N802
        points = completed.submission.case.key_points if settings.SHOW_ANSWERS else ()
        return KeyPointAnswerSerializer(points, many=True).data

    @extend_schema_field(GoodAnswerSerializer(many=True))
    def get_goodAnswers(self, completed):  # noqa: N802
        if not settings.SHOW_ANSWERS:
            return []
        case = completed.submission.case
        expected = {decision.id: decision for decision in case.expected_decisions}
        return [
            {"scenarioId": scenario.id, "question": expected[each].question, "notes": expected[each].good_answer_notes}
            for scenario in case.scenarios
            for each in scenario.expected_decision_ids
        ]


class ProgressSerializer(serializers.Serializer):
    check = serializers.ChoiceField(CHECKS)
    status = serializers.ChoiceField(["running", "done", "skipped", "failed"])


class ExampleListSerializer(serializers.Serializer):
    examples = serializers.ListField(child=serializers.CharField())


class ExampleSerializer(serializers.Serializer):
    name = serializers.CharField()
    document = serializers.CharField(source="completed.submission.markdown")
    answers = serializers.SerializerMethodField()
    result = ResultSerializer(source="completed")

    @extend_schema_field(AnswerSerializer(many=True))
    def get_answers(self, example):
        return [
            {
                "scenarioId": answer.scenario_id,
                "decisionIds": answer.decision_ids,
                "nodeIds": answer.node_ids,
                "explanation": answer.explanation,
                "notHandled": answer.not_handled,
            }
            for answer in example.completed.submission.answers
        ]
