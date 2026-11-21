from typing import Any

from fastapi import FastAPI

# The frontend generates its types from this schema (pnpm gen:api), so the contract is
# asserted on the published OpenAPI document, not on FastAPI's internal route objects.
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def collect_operations(app: FastAPI) -> list[tuple[str, str, dict[str, Any]]]:
    paths: dict[str, dict[str, Any]] = app.openapi()["paths"]
    return [
        (path, method, operation)
        for path, path_item in paths.items()
        for method, operation in path_item.items()
        if method in HTTP_METHODS
    ]


def test_openapi_routes_declare_summary_and_response_model(app: FastAPI) -> None:
    operations = collect_operations(app)

    assert operations, "expected at least one documented operation"
    for path, method, operation in operations:
        success_content = operation["responses"]["200"].get("content", {})
        success_schema = success_content.get("application/json", {}).get("schema", {})

        assert operation.get("summary"), f"{method.upper()} {path} is missing summary="
        assert "$ref" in success_schema, f"{method.upper()} {path} is missing response_model="


def test_openapi_schema_documents_health_endpoint(app: FastAPI) -> None:
    documented_paths = {path for path, _, _ in collect_operations(app)}

    assert "/health" in documented_paths


def test_openapi_readiness_documents_503_with_error_shape(app: FastAPI) -> None:
    operation = app.openapi()["paths"]["/health/ready"]["get"]

    error_schema = operation["responses"]["503"]["content"]["application/json"]["schema"]

    assert error_schema == {"$ref": "#/components/schemas/ErrorOut"}
