from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view
from rest_framework.response import Response

from design_it.core.serializers import ErrorSerializer

from .registry import CASES, get_case
from .serializers import CaseListSerializer, CaseSerializer


@extend_schema(operation_id="list_cases", responses=CaseListSerializer)
@api_view(["GET"])
def case_list(_request):
    return Response(CaseListSerializer({"cases": CASES.values()}).data)


@extend_schema(operation_id="get_case", responses={200: CaseSerializer, 404: ErrorSerializer})
@api_view(["GET"])
def case_detail(_request, case_id):
    return Response(CaseSerializer(get_case(case_id)).data)
