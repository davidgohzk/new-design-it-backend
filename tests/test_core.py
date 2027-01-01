import asyncio
import json

from django.test import Client

from tests.asgi import json_headers, request

ANSWER = {"scenarioId": "s", "decisionIds": [], "nodeIds": [], "explanation": ""}
# A valid request that costs nothing: it is refused once the case is looked up.
UNKNOWN_CASE = {"caseId": "nope", "document": "", "answers": []}


def post_json(client, path, body, **extra):
    return client.post(path, data=json.dumps(body), content_type="application/json", **extra)


def test_invalid_request_names_the_first_bad_field(client):
    response = post_json(client, "/api/assessments", {})
    assert response.status_code == 400
    assert response.json() == {"error": {"code": "invalid_request", "message": "caseId: This field is required."}}


def test_invalid_request_points_into_nested_lists(client):
    response = post_json(client, "/api/assessments", {"caseId": "x", "document": "", "answers": [ANSWER, {**ANSWER, "scenarioId": ""}]})
    assert response.status_code == 400
    assert response.json()["error"]["message"] == "answers.1.scenarioId: This field may not be blank."


def test_malformed_json_is_reported(client):
    response = client.post("/api/assessments", data="{not json", content_type="application/json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_json"


def test_wrong_method_is_reported(client):
    response = client.get("/api/assessments")
    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"


def test_unknown_path_answers_json(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not found."}}


def test_api_error_keeps_its_status_code_and_headers(client):
    response = client.get("/test/busy")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "busy"
    assert response["Retry-After"] == "5"


def test_crash_answers_json_without_details():
    response = Client(raise_request_exception=False).get("/test/crash")
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "server_error"
    assert "boom" not in response.content.decode()


def test_rate_limit_per_client(client, settings):
    settings.RATE_LIMIT_PER_MINUTE = 3
    responses = [post_json(client, "/api/assessments", UNKNOWN_CASE) for _ in range(4)]
    assert [response.status_code for response in responses] == [404, 404, 404, 429]
    assert responses[-1].json()["error"]["code"] == "rate_limited"
    assert int(responses[-1]["Retry-After"]) >= 1

    other = post_json(client, "/api/assessments", UNKNOWN_CASE, REMOTE_ADDR="10.0.0.2")
    assert other.status_code == 404


def test_daily_limit_applies_too(client, settings):
    settings.RATE_LIMIT_PER_DAY = 2
    statuses = [post_json(client, "/api/assessments", UNKNOWN_CASE).status_code for _ in range(3)]
    assert statuses == [404, 404, 429]


def test_forged_forwarded_for_does_not_reset_the_limit(client, settings):
    settings.RATE_LIMIT_PER_MINUTE = 1
    assert post_json(client, "/api/assessments", UNKNOWN_CASE).status_code == 404
    forged = post_json(client, "/api/assessments", UNKNOWN_CASE, HTTP_X_FORWARDED_FOR="1.2.3.4")
    assert forged.status_code == 429


def test_health_is_never_rate_limited(client, settings):
    settings.RATE_LIMIT_PER_MINUTE = 1
    assert [client.get("/health").status_code for _ in range(5)] == [200] * 5
    assert [client.get("/").status_code for _ in range(5)] == [200] * 5


def preflight(client, origin):
    return client.options(
        "/api/assessments",
        HTTP_ORIGIN=origin,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type",
    )


def test_cors_allows_only_configured_origins(client):
    allowed = preflight(client, "http://localhost:5173")
    assert allowed.status_code == 200
    assert allowed["Access-Control-Allow-Origin"] == "http://localhost:5173"

    denied = preflight(client, "https://evil.example")
    assert "Access-Control-Allow-Origin" not in denied


def test_cors_wildcard_allows_any_origin(client, settings):
    settings.CORS_ALLOW_ALL_ORIGINS = True
    response = preflight(client, "https://anywhere.example")
    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == "*"


def test_cors_exposes_retry_after(client):
    response = client.get("/health", HTTP_ORIGIN="http://localhost:5173")
    assert response["Access-Control-Expose-Headers"] == "Retry-After"


def asgi_post(headers, body=b""):
    status, response_headers, chunks, received = asyncio.run(request("/api/assessments", body, headers))
    return status, response_headers, json.loads("".join(chunk for _at, chunk in chunks)), bool(received)


def test_oversized_body_is_rejected_before_it_is_read():
    status, _headers, body, read = asgi_post([(b"content-type", b"application/json"), (b"content-length", b"600000")])
    assert status == 413
    assert body["error"]["code"] == "payload_too_large"
    assert not read


def test_body_without_length_is_rejected():
    status, _headers, body, read = asgi_post([(b"content-type", b"application/json")])
    assert status == 411
    assert body["error"]["code"] == "length_required"
    assert not read


def test_rejected_body_still_carries_cors_for_an_allowed_origin():
    headers = [(b"content-length", b"600000"), (b"origin", b"http://localhost:5173")]
    _status, response_headers, _body, _read = asgi_post(headers)
    assert response_headers[b"access-control-allow-origin"] == b"http://localhost:5173"

    _status, response_headers, _body, _read = asgi_post([(b"content-length", b"600000"), (b"origin", b"https://evil.example")])
    assert b"access-control-allow-origin" not in response_headers


def test_body_within_the_limit_reaches_the_app():
    payload = json.dumps(UNKNOWN_CASE).encode()
    status, _headers, body, read = asgi_post(json_headers(payload), payload)
    assert (status, body["error"]["code"]) == (404, "unknown_case")
    assert read
