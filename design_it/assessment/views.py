from adrf.views import APIView
from django.conf import settings
from drf_spectacular.utils import OpenApiResponse, PolymorphicProxySerializer, extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from design_it.cases.registry import get_case
from design_it.core.errors import ApiError
from design_it.core.serializers import ErrorDetailSerializer, ErrorSerializer
from design_it.core.sse import event_stream
from design_it.llm.client import get_llm

from .examples import EXAMPLES, get_example, read_answers
from .serializers import (
    ExampleListSerializer,
    ExampleSerializer,
    ProgressSerializer,
    ResultSerializer,
    SubmissionSerializer,
)
from .stream import assessment_events, check_capacity
from .submission import read_submission

_EVENTS = PolymorphicProxySerializer(
    component_name="AssessmentEventData",
    serializers=[ProgressSerializer, ResultSerializer, ErrorDetailSerializer],
    resource_type_field_name=None,
)


class AssessmentView(APIView):
    """Everything that can be refused is refused here, with a normal error, before the stream opens."""

    @extend_schema(
        operation_id="assess_design",
        description="Streams `progress` events, then one `result` or `error` event.",
        request=SubmissionSerializer,
        responses={
            (200, "text/event-stream"): OpenApiResponse(_EVENTS, description="The data of each event."),
            (400, "application/json"): ErrorSerializer,
            (404, "application/json"): ErrorSerializer,
            (503, "application/json"): ErrorSerializer,
        },
    )
    async def post(self, request):
        serializer = SubmissionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sent = serializer.validated_data
        case = get_case(sent["caseId"])
        llm = get_llm()
        check_capacity()
        submission = read_submission(case, sent["document"], read_answers(sent["answers"]))
        return event_stream(assessment_events(submission, llm))


@extend_schema(operation_id="list_examples", responses={200: ExampleListSerializer, 404: ErrorSerializer})
@api_view(["GET"])
def example_list(_request, case_id):
    get_case(case_id)
    return Response({"examples": list(EXAMPLES.get(case_id, {})) if settings.SHOW_ANSWERS else []})


@extend_schema(operation_id="get_example", responses={200: ExampleSerializer, 404: ErrorSerializer})
@api_view(["GET"])
def example_detail(_request, case_id, name):
    if not settings.SHOW_ANSWERS:
        raise ApiError(404, "examples_off", "Examples are turned off on this server.")
    return Response(ExampleSerializer(get_example(case_id, name)).data)
