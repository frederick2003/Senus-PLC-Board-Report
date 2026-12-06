"""The document stores: local folder and S3 (with a stubbed client, never real AWS)."""

import io
from collections.abc import Iterator
from pathlib import Path

import boto3
import pytest
from botocore.response import StreamingBody
from botocore.stub import Stubber
from pydantic import PostgresDsn

from app.core.config import Settings
from app.services.extraction.storage import (
    LocalDocumentStore,
    S3DocumentStore,
    build_document_store,
    build_storage_key,
)

SHA256 = "a" * 64
KEY = f"documents/{SHA256}.pdf"
CONTENT = b"%PDF-1.7\n% stored\n%%EOF\n"
BUCKET = "senus-documents-test"
DATABASE_URL = PostgresDsn("postgresql+asyncpg://u:p@localhost:5432/db")


def test_build_storage_key_is_content_addressed() -> None:
    assert build_storage_key(SHA256) == KEY


@pytest.mark.parametrize("bad_sha256", ["", "A" * 64, "a" * 63, "../" + "a" * 61])
def test_build_storage_key_rejects_non_hex_digests(bad_sha256: str) -> None:
    with pytest.raises(ValueError, match="64 lowercase hex"):
        build_storage_key(bad_sha256)


def list_stored_files(root: Path) -> list[Path]:
    """Every file under the store root, so a leftover `.partial` file would show up."""
    return sorted(path.relative_to(root) for path in root.rglob("*") if path.is_file())


async def test_local_store_puts_and_reads_a_document(tmp_path: Path) -> None:
    store = LocalDocumentStore(tmp_path)
    assert not await store.contains(KEY)

    await store.put(KEY, CONTENT)

    assert await store.contains(KEY)
    assert await store.read(KEY) == CONTENT
    assert list_stored_files(tmp_path) == [Path("documents") / f"{SHA256}.pdf"]


async def test_local_store_rejects_keys_outside_its_root(tmp_path: Path) -> None:
    store = LocalDocumentStore(tmp_path / "store")

    with pytest.raises(ValueError, match="escapes"):
        await store.put("../outside.pdf", CONTENT)


@pytest.fixture
def s3_stub() -> Iterator[tuple[S3DocumentStore, Stubber]]:
    # Fake credentials and a stubber: every call is answered locally, never sent to AWS.
    client = boto3.client(
        "s3",
        region_name="eu-west-1",
        aws_access_key_id="testing",
        aws_secret_access_key="testing",  # noqa: S106 - a stub credential, not a secret
    )
    with Stubber(client) as stubber:
        yield S3DocumentStore(client, BUCKET), stubber
        stubber.assert_no_pending_responses()


async def test_s3_store_contains_is_false_for_missing_key(
    s3_stub: tuple[S3DocumentStore, Stubber],
) -> None:
    store, stubber = s3_stub
    stubber.add_client_error(
        "head_object",
        service_error_code="404",
        http_status_code=404,
        expected_params={"Bucket": BUCKET, "Key": KEY},
    )

    assert not await store.contains(KEY)


async def test_s3_store_contains_is_true_for_existing_key(
    s3_stub: tuple[S3DocumentStore, Stubber],
) -> None:
    store, stubber = s3_stub
    stubber.add_response("head_object", {}, {"Bucket": BUCKET, "Key": KEY})

    assert await store.contains(KEY)


async def test_s3_store_contains_reraises_other_errors(
    s3_stub: tuple[S3DocumentStore, Stubber],
) -> None:
    store, stubber = s3_stub
    stubber.add_client_error("head_object", service_error_code="403", http_status_code=403)

    with pytest.raises(Exception, match="403"):
        await store.contains(KEY)


async def test_s3_store_puts_under_documents_key_as_pdf(
    s3_stub: tuple[S3DocumentStore, Stubber],
) -> None:
    store, stubber = s3_stub
    stubber.add_response(
        "put_object",
        {},
        {"Bucket": BUCKET, "Key": KEY, "Body": CONTENT, "ContentType": "application/pdf"},
    )

    await store.put(KEY, CONTENT)


async def test_s3_store_reads_object_body(s3_stub: tuple[S3DocumentStore, Stubber]) -> None:
    store, stubber = s3_stub
    body = StreamingBody(io.BytesIO(CONTENT), len(CONTENT))
    stubber.add_response("get_object", {"Body": body}, {"Bucket": BUCKET, "Key": KEY})

    assert await store.read(KEY) == CONTENT


def test_build_document_store_selects_local_by_default(tmp_path: Path) -> None:
    settings = Settings(
        app_env="test", database_url=DATABASE_URL, document_store_path=tmp_path, _env_file=None
    )

    store = build_document_store(settings)

    assert isinstance(store, LocalDocumentStore)
    assert store.root == tmp_path


def test_build_document_store_selects_s3_with_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-1")
    settings = Settings(
        app_env="test",
        database_url=DATABASE_URL,
        document_store="s3",
        s3_bucket=BUCKET,
        _env_file=None,
    )

    store = build_document_store(settings)

    assert isinstance(store, S3DocumentStore)
    assert store.bucket == BUCKET
