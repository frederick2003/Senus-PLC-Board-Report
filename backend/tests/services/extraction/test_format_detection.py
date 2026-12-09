"""AC-2: the format comes from the file's bytes, never its extension."""

from pathlib import Path

import pytest
from source_corpus import (
    FIXTURE_DOCX_NAMED_PDF_BYTES,
    FIXTURE_PDF_BYTES,
    FIXTURE_REAL_DOCX_BYTES,
    PRESS_RELEASE_PATH,
    SourceCorpus,
    build_source_corpus,
    sha256_of,
    write_source_file,
)

from app.core.exceptions import UnsupportedFormat
from app.services.extraction.ingest import detect_media_type, verify_document
from app.services.extraction.storage import PDF_MEDIA_TYPE


@pytest.fixture
def source_corpus(tmp_path: Path) -> SourceCorpus:
    return build_source_corpus(tmp_path)


@pytest.mark.parametrize("content", [FIXTURE_PDF_BYTES, FIXTURE_DOCX_NAMED_PDF_BYTES])
def test_detect_media_type_accepts_pdf_magic_bytes(content: bytes) -> None:
    assert detect_media_type(content) == PDF_MEDIA_TYPE


@pytest.mark.parametrize(
    "content",
    [
        FIXTURE_REAL_DOCX_BYTES,
        b"",
        b"plain text, not a document",
        b"%PDF",  # truncated magic
        b" %PDF-1.7\n",  # magic not at the start
    ],
)
def test_detect_media_type_rejects_non_pdf_as_unsupported_format(content: bytes) -> None:
    with pytest.raises(UnsupportedFormat) as raised:
        detect_media_type(content)

    assert raised.value.code == "unsupported_format"


async def test_verify_document_treats_docx_named_pdf_as_pdf(source_corpus: SourceCorpus) -> None:
    press_release = source_corpus.catalog.documents[1]
    assert press_release.path.endswith(".docx")

    verified = await verify_document(source_corpus.source_dir, press_release)

    assert verified.media_type == PDF_MEDIA_TYPE


async def test_verify_document_rejects_real_docx_naming_the_file(
    source_corpus: SourceCorpus,
) -> None:
    write_source_file(source_corpus.source_dir, PRESS_RELEASE_PATH, FIXTURE_REAL_DOCX_BYTES)
    # The catalogue's hash must match for the format check to be reached.
    press_release = source_corpus.catalog.documents[1].model_copy(
        update={"sha256": sha256_of(FIXTURE_REAL_DOCX_BYTES)}
    )

    with pytest.raises(UnsupportedFormat, match=PRESS_RELEASE_PATH):
        await verify_document(source_corpus.source_dir, press_release)
