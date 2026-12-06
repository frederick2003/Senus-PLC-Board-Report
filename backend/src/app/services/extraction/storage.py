"""Where original source documents are kept: a local folder in dev and tests, S3 in prod.

Keys are content-addressed (`documents/<sha256>.pdf`), so storing the same file twice is a no-op
and a stored file can never be silently replaced by different bytes under the same key.
"""

import asyncio
import re
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import boto3
from botocore.exceptions import ClientError

from app.core.config import Settings

if TYPE_CHECKING:
    from mypy_boto3_s3 import S3Client

SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
DOCUMENT_KEY_PREFIX = "documents"
PDF_MEDIA_TYPE = "application/pdf"
S3_NOT_FOUND_CODES = frozenset({"404", "NoSuchKey", "NotFound"})


def build_storage_key(sha256: str) -> str:
    """The key a document is stored under: `documents/<sha256>.pdf`.

    Raises:
        ValueError: if `sha256` is not 64 lowercase hex characters, so a key can never
            contain a path separator or `..`.
    """
    if not SHA256_PATTERN.fullmatch(sha256):
        raise ValueError("sha256 must be 64 lowercase hex characters")
    return f"{DOCUMENT_KEY_PREFIX}/{sha256}.pdf"


class DocumentStore(Protocol):
    async def contains(self, key: str) -> bool: ...

    async def put(self, key: str, content: bytes) -> None: ...

    async def read(self, key: str) -> bytes: ...


class LocalDocumentStore:
    """Stores documents under a root folder, mirroring the S3 key layout."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def resolve_path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root.resolve()):
            raise ValueError("storage key escapes the document store root")
        return path

    async def contains(self, key: str) -> bool:
        return await asyncio.to_thread(self.resolve_path(key).is_file)

    async def put(self, key: str, content: bytes) -> None:
        await asyncio.to_thread(self.write_atomically, self.resolve_path(key), content)

    async def read(self, key: str) -> bytes:
        return await asyncio.to_thread(self.resolve_path(key).read_bytes)

    @staticmethod
    def write_atomically(path: Path, content: bytes) -> None:
        # Write then rename, so an interrupted put never leaves a truncated file under the key.
        path.parent.mkdir(parents=True, exist_ok=True)
        partial_path = path.with_name(f"{path.name}.partial")
        partial_path.write_bytes(content)
        partial_path.replace(path)


class S3DocumentStore:
    """Stores documents in one S3 bucket. Credentials come from the EC2 instance role."""

    def __init__(self, client: "S3Client", bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    async def contains(self, key: str) -> bool:
        # boto3 is synchronous, so every call runs in a thread to keep the event loop free.
        try:
            await asyncio.to_thread(self.client.head_object, Bucket=self.bucket, Key=key)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in S3_NOT_FOUND_CODES:
                return False
            raise
        return True

    async def put(self, key: str, content: bytes) -> None:
        await asyncio.to_thread(
            self.client.put_object,
            Bucket=self.bucket,
            Key=key,
            Body=content,
            ContentType=PDF_MEDIA_TYPE,
        )

    async def read(self, key: str) -> bytes:
        response = await asyncio.to_thread(self.client.get_object, Bucket=self.bucket, Key=key)
        return await asyncio.to_thread(response["Body"].read)


def build_document_store(settings: Settings) -> DocumentStore:
    """The store `DOCUMENT_STORE` selects; Settings already require a bucket for `s3`."""
    if settings.document_store == "local":
        return LocalDocumentStore(settings.document_store_path)
    if settings.s3_bucket is None:
        raise ValueError("S3_BUCKET must be set when DOCUMENT_STORE is s3")
    return S3DocumentStore(boto3.client("s3"), settings.s3_bucket)
