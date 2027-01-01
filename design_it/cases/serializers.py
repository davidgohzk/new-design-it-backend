"""What the engineer may see. Key points, expected decisions and rubric anchors are the answers, so
they are left out here; a field reaches the browser only by being added to this file.
"""

from rest_framework import serializers


class CaseSummarySerializer(serializers.Serializer):
    id = serializers.CharField()
    title = serializers.CharField()
    clientName = serializers.CharField(source="client_name")
    clientRole = serializers.CharField(source="client_role")
    summary = serializers.CharField()


class CaseListSerializer(serializers.Serializer):
    cases = CaseSummarySerializer(many=True)


class ScenarioSerializer(serializers.Serializer):
    id = serializers.CharField()
    given = serializers.CharField()
    when = serializers.CharField()
    then = serializers.CharField()


class CaseSerializer(CaseSummarySerializer):
    problemMarkdown = serializers.CharField(source="problem")
    scenarios = ScenarioSerializer(many=True)
