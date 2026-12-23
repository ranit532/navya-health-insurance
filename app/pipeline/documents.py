"""Document parsing and upload checks.

- LocalPdfParser (MOCK): text layer via pypdf. Image-only scans return no text and are reported as
  "OCR unavailable in MOCK". OCR is done by Bedrock Data Automation in AWS (Phase 3).
- Uploads: size limit, real file type from magic bytes (not the client's content type), reject PDFs
  with JavaScript or embedded files, hold in quarantine until the check passes.
"""

from __future__ import annotations

import io
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

OCR_UNAVAILABLE = (
    "[OCR unavailable in MOCK: image-only scan. Bedrock Data Automation reads it in AWS]"
)


@dataclass
class ParsedDocument:
    document_id: str
    doc_type: str
    text: str
    pages: int
    ocr_needed: bool
    source: str  # "dataset" or "upload"


def parse_pdf_bytes(data: bytes) -> tuple[str, int]:
    reader = PdfReader(io.BytesIO(data))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    return text, len(reader.pages)


def parse_pdf_file(path: Path) -> tuple[str, int]:
    return parse_pdf_bytes(path.read_bytes())


class UploadRejected(Exception):
    pass


@dataclass
class Upload:
    upload_id: str
    owner_sub: str
    owner_tenant: str
    owner_customer: str | None
    doc_type: str
    filename: str
    size: int
    status: str  # quarantined -> released | rejected
    created: float
    text: str = ""
    pages: int = 0
    findings: list[str] = field(default_factory=list)


ALLOWED_DOC_TYPES = {
    "discharge_summary",
    "final_bill",
    "payment_receipt",
    "investigation_report",
    "prescription",
    "id_proof",
    "claim_form",
}


class UploadStore:
    """MOCK stand-in for presigned uploads to a private bucket with a quarantine prefix."""

    def __init__(self, max_bytes: int) -> None:
        self.max_bytes = max_bytes
        self._items: dict[str, Upload] = {}
        self._lock = threading.Lock()

    def accept(
        self,
        data: bytes,
        filename: str,
        doc_type: str,
        owner_sub: str,
        owner_tenant: str,
        owner_customer: str | None,
    ) -> Upload:
        if doc_type not in ALLOWED_DOC_TYPES:
            raise UploadRejected("unsupported document type")
        if len(data) > self.max_bytes:
            raise UploadRejected("file too large")
        up = Upload(
            upload_id="up_" + uuid.uuid4().hex[:12],
            owner_sub=owner_sub,
            owner_tenant=owner_tenant,
            owner_customer=owner_customer,
            doc_type=doc_type,
            filename=filename[:120],
            size=len(data),
            status="quarantined",
            created=time.time(),
        )
        # "Scan" in quarantine: real type from magic bytes, active content, parseability.
        if not data.startswith(b"%PDF-"):
            up.findings.append("not a PDF (magic bytes)")
        lowered = data.lower()
        for marker in (b"/javascript", b"/js ", b"/launch", b"/embeddedfile"):
            if marker in lowered:
                up.findings.append(f"active content: {marker.decode().strip()}")
        if not up.findings:
            try:
                up.text, up.pages = parse_pdf_bytes(data)
            except (PdfReadError, ValueError):
                up.findings.append("unreadable PDF")
        up.status = "rejected" if up.findings else "released"
        with self._lock:
            self._items[up.upload_id] = up
        if up.status == "rejected":
            raise UploadRejected("; ".join(up.findings))
        return up

    def get(self, upload_id: str) -> Upload | None:
        with self._lock:
            return self._items.get(upload_id)
