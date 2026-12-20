"""Persistence layer for True-To-Cost (ADR-008).

Provides an abstract `CaseStore` interface with:
- `InMemoryCaseStore`: explicit dev/test fallback (`storage_mode="memory"`, `durable=False`)
- `LocalJsonCaseStore`: local disk JSON + raw bytes store (`storage_mode="local"`, `durable=True`)
- `FirestoreGcsCaseStore`: production GCP adapter stub/ready implementation
  (`storage_mode="firestore_gcs"`, `durable=True`) that NEVER silently falls
  back to memory after production errors.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pydantic import ValidationError

from app.config import AppConfig, get_config
from app.schemas import (
    AuditEvent,
    CaseRecord,
    CaseSession,
    CaseStatus,
    DocumentRecord,
    DocumentType,
    ExecutionMode,
    Extraction,
    utc_now_iso,
)

logger = logging.getLogger(__name__)


class StorageBackendError(RuntimeError):
    """Raised when the configured storage backend fails (never silently swallowed)."""


_SAFE_ID_RE = re.compile(r"[^A-Za-z0-9._-]")


def _safe_segment(value: str) -> str:
    cleaned = _SAFE_ID_RE.sub("_", value).strip("._")
    return cleaned or "item"


class CaseStore(ABC):
    """Abstract repository interface for case aggregates and document bytes."""

    storage_mode: str
    durable: bool

    @abstractmethod
    def create_case(self, case: CaseRecord) -> CaseRecord:
        """Persist a newly created case record."""

    @abstractmethod
    def get_case(self, case_id: str) -> CaseRecord | None:
        """Return a case record by ID, or None if not found."""

    @abstractmethod
    def save_case(self, case: CaseRecord) -> CaseRecord:
        """Persist updates to an existing case record."""

    @abstractmethod
    def delete_case(self, case_id: str) -> bool:
        """Delete a case record and associated document bytes."""

    @abstractmethod
    def put_document_bytes(
        self,
        case_id: str,
        document_id: str,
        filename: str,
        data: bytes,
        content_type: str,
    ) -> str:
        """Store raw document bytes and return an opaque storage key."""

    @abstractmethod
    def get_document_bytes(self, storage_key: str) -> bytes | None:
        """Retrieve raw document bytes for an authorized caller."""

    @abstractmethod
    def delete_document_bytes(self, storage_key: str) -> None:
        """Remove stored document bytes if present."""

    @abstractmethod
    def find_session_by_token_hash(self, token_hash: str) -> CaseSession | None:
        """Look up a CaseSession by its SHA-256 token hash."""

    @abstractmethod
    def revoke_session(self, case_id: str, token_hash: str) -> bool:
        """Mark a matching session as revoked immediately."""

    @abstractmethod
    def append_audit_event(self, case_id: str, event: AuditEvent) -> AuditEvent:
        """Append an AuditEvent to the case's append-only chain."""


class InMemoryCaseStore(CaseStore):
    """Explicit local development / test in-memory store (non-durable)."""

    storage_mode = "memory"
    durable = False

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._cases: dict[str, CaseRecord] = {}
        self._docs: dict[str, bytes] = {}
        self._session_index: dict[str, str] = {}  # token_hash -> case_id

    def create_case(self, case: CaseRecord) -> CaseRecord:
        with self._lock:
            copied = case.model_copy(deep=True)
            self._cases[copied.case_id] = copied
            for sess in copied.sessions:
                self._session_index[sess.token_hash] = copied.case_id
            return copied.model_copy(deep=True)

    def get_case(self, case_id: str) -> CaseRecord | None:
        with self._lock:
            case = self._cases.get(case_id)
            return case.model_copy(deep=True) if case is not None else None

    def save_case(self, case: CaseRecord) -> CaseRecord:
        with self._lock:
            if case.case_id not in self._cases:
                raise StorageBackendError(f"Case not found for update: {case.case_id}")
            copied = case.model_copy(deep=True)
            copied.updated_at = utc_now_iso()
            self._cases[copied.case_id] = copied
            for sess in copied.sessions:
                self._session_index[sess.token_hash] = copied.case_id
            return copied.model_copy(deep=True)

    def delete_case(self, case_id: str) -> bool:
        with self._lock:
            case = self._cases.pop(case_id, None)
            if case is None:
                return False
            for sess in case.sessions:
                self._session_index.pop(sess.token_hash, None)
            for doc in case.documents:
                self._docs.pop(doc.storage_key, None)
            return True

    def put_document_bytes(
        self,
        case_id: str,
        document_id: str,
        filename: str,
        data: bytes,
        content_type: str,
    ) -> str:
        safe_name = _safe_segment(Path(filename).name)
        key = f"memory://cases/{_safe_segment(case_id)}/documents/{_safe_segment(document_id)}/{safe_name}"
        with self._lock:
            self._docs[key] = bytes(data)
        return key

    def get_document_bytes(self, storage_key: str) -> bytes | None:
        with self._lock:
            return self._docs.get(storage_key)

    def delete_document_bytes(self, storage_key: str) -> None:
        with self._lock:
            self._docs.pop(storage_key, None)

    def find_session_by_token_hash(self, token_hash: str) -> CaseSession | None:
        with self._lock:
            case_id = self._session_index.get(token_hash)
            if not case_id:
                return None
            case = self._cases.get(case_id)
            if case is None:
                return None
            for sess in case.sessions:
                if sess.token_hash == token_hash:
                    return sess.model_copy(deep=True)
            return None

    def revoke_session(self, case_id: str, token_hash: str) -> bool:
        with self._lock:
            case = self._cases.get(case_id)
            if case is None:
                return False
            for sess in case.sessions:
                if sess.token_hash == token_hash:
                    sess.revoked_at = utc_now_iso()
                    case.updated_at = utc_now_iso()
                    return True
            return False

    def append_audit_event(self, case_id: str, event: AuditEvent) -> AuditEvent:
        with self._lock:
            case = self._cases.get(case_id)
            if case is None:
                raise StorageBackendError(
                    f"Cannot append audit event; unknown case: {case_id}"
                )
            copied = event.model_copy(deep=True)
            case.audit_events.append(copied)
            case.updated_at = utc_now_iso()
            return copied.model_copy(deep=True)


class LocalJsonCaseStore(CaseStore):
    """Durable local-filesystem JSON + binary store for offline development."""

    storage_mode = "local"
    durable = True

    def __init__(self, base_dir: Path) -> None:
        self._lock = threading.RLock()
        self._base_dir = base_dir
        self._cases_dir = base_dir / "cases"
        self._cases_dir.mkdir(parents=True, exist_ok=True)

    def _case_path(self, case_id: str) -> Path:
        return self._cases_dir / f"{_safe_segment(case_id)}.json"

    def _write_json_atomic(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, ensure_ascii=False, indent=2)
            os.replace(tmp_name, path)
        except Exception as exc:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise StorageBackendError(
                f"Failed to persist local JSON state: {exc}"
            ) from exc

    def create_case(self, case: CaseRecord) -> CaseRecord:
        with self._lock:
            copied = case.model_copy(deep=True)
            self._write_json_atomic(
                self._case_path(copied.case_id), copied.model_dump(mode="json")
            )
            return copied

    def get_case(self, case_id: str) -> CaseRecord | None:
        with self._lock:
            path = self._case_path(case_id)
            if not path.exists():
                return None
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                return CaseRecord.model_validate(data)
            except Exception as exc:
                raise StorageBackendError(
                    f"Failed to read case {case_id}: {exc}"
                ) from exc

    def save_case(self, case: CaseRecord) -> CaseRecord:
        with self._lock:
            path = self._case_path(case.case_id)
            if not path.exists():
                raise StorageBackendError(f"Case not found for update: {case.case_id}")
            copied = case.model_copy(deep=True)
            copied.updated_at = utc_now_iso()
            self._write_json_atomic(path, copied.model_dump(mode="json"))
            return copied

    def delete_case(self, case_id: str) -> bool:
        with self._lock:
            path = self._case_path(case_id)
            if not path.exists():
                return False
            case = self.get_case(case_id)
            path.unlink(missing_ok=True)
            if case:
                for doc in case.documents:
                    self.delete_document_bytes(doc.storage_key)
            return True

    def put_document_bytes(
        self,
        case_id: str,
        document_id: str,
        filename: str,
        data: bytes,
        content_type: str,
    ) -> str:
        safe_name = _safe_segment(Path(filename).name)
        rel = (
            Path("blobs")
            / _safe_segment(case_id)
            / _safe_segment(document_id)
            / safe_name
        )
        full = self._base_dir / rel
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(data)
        return str(rel).replace("\\", "/")

    def get_document_bytes(self, storage_key: str) -> bytes | None:
        base = self._base_dir.resolve()
        full = (self._base_dir / storage_key).resolve()
        if not full.is_relative_to(base):
            raise StorageBackendError("Invalid storage key path traversal attempt")
        if not full.exists():
            return None
        return full.read_bytes()

    def delete_document_bytes(self, storage_key: str) -> None:
        base = self._base_dir.resolve()
        full = (self._base_dir / storage_key).resolve()
        if full.is_relative_to(base):
            full.unlink(missing_ok=True)

    def find_session_by_token_hash(self, token_hash: str) -> CaseSession | None:
        with self._lock:
            for path in self._cases_dir.glob("*.json"):
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    for sess in data.get("sessions", []):
                        if sess.get("token_hash") == token_hash:
                            return CaseSession.model_validate(sess)
                except (OSError, json.JSONDecodeError, ValidationError) as exc:
                    logger.warning(
                        "Skipping unreadable case file file=%s error_type=%s",
                        path.name,
                        type(exc).__name__,
                    )
                    continue
            return None

    def revoke_session(self, case_id: str, token_hash: str) -> bool:
        with self._lock:
            case = self.get_case(case_id)
            if case is None:
                return False
            for sess in case.sessions:
                if sess.token_hash == token_hash:
                    sess.revoked_at = utc_now_iso()
                    self.save_case(case)
                    return True
            return False

    def append_audit_event(self, case_id: str, event: AuditEvent) -> AuditEvent:
        with self._lock:
            case = self.get_case(case_id)
            if case is None:
                raise StorageBackendError(
                    f"Cannot append audit event; unknown case: {case_id}"
                )
            copied = event.model_copy(deep=True)
            case.audit_events.append(copied)
            self.save_case(case)
            return copied


class FirestoreGcsCaseStore(CaseStore):
    """Production Google Cloud Firestore + private GCS adapter.

    Never silently falls back to in-memory storage if GCP libraries or
    credentials are missing or fail during a request.
    """

    storage_mode = "firestore_gcs"
    durable = True

    def __init__(
        self,
        firestore_database: str,
        gcs_bucket: str,
        *,
        firestore_client: Any | None = None,
        storage_client: Any | None = None,
    ) -> None:
        if not gcs_bucket.strip():
            raise StorageBackendError(
                "GCS_BUCKET must be configured when STORAGE_MODE=gcp"
            )
        if firestore_client is None or storage_client is None:
            try:
                from google.cloud import (
                    firestore,  # type: ignore[import-untyped]
                    storage,  # type: ignore[import-untyped]
                )
            except ImportError as exc:
                raise StorageBackendError(
                    "GCP storage dependencies (google-cloud-firestore, google-cloud-storage) "
                    "are not installed. Refusing to fall back silently."
                ) from exc
        else:
            firestore = None
            storage = None

        try:
            self._db = (
                firestore_client
                if firestore_client is not None
                else firestore.Client(database=firestore_database)
            )
            self._storage_client = (
                storage_client if storage_client is not None else storage.Client()
            )
            self._bucket = self._storage_client.bucket(gcs_bucket)
            self._bucket_name = gcs_bucket
        except StorageBackendError:
            raise
        except Exception as exc:
            raise StorageBackendError(
                f"Failed to initialize GCP clients: {exc}"
            ) from exc

    def _doc_ref(self, case_id: str) -> Any:
        return self._db.collection("cases").document(case_id)

    def _session_index_ref(self, token_hash: str) -> Any:
        return self._db.collection("sessions_index").document(token_hash)

    @staticmethod
    def _session_index_payload(case_id: str, sess: CaseSession) -> dict[str, Any]:
        return {
            "token_hash": sess.token_hash,
            "case_id": case_id,
            "session_id": sess.session_id,
            "expires_at": sess.expires_at,
            "revoked_at": sess.revoked_at,
        }

    @staticmethod
    def _extract_session_hashes(raw: dict[str, Any] | None) -> set[str]:
        if not raw:
            return set()
        return {
            sess["token_hash"]
            for sess in raw.get("sessions", [])
            if isinstance(sess, dict) and sess.get("token_hash")
        }

    def create_case(self, case: CaseRecord) -> CaseRecord:
        try:
            copied = case.model_copy(deep=True)
            doc_ref = self._doc_ref(copied.case_id)
            existing_snap = doc_ref.get()
            old_hashes = (
                self._extract_session_hashes(existing_snap.to_dict())
                if getattr(existing_snap, "exists", False)
                else set()
            )
            new_hashes = {s.token_hash for s in copied.sessions if s.token_hash}

            batch = self._db.batch()
            batch.set(doc_ref, copied.model_dump(mode="json"))
            for stale_hash in old_hashes - new_hashes:
                batch.delete(self._session_index_ref(stale_hash))
            for sess in copied.sessions:
                if sess.token_hash:
                    batch.set(
                        self._session_index_ref(sess.token_hash),
                        self._session_index_payload(copied.case_id, sess),
                    )
            batch.commit()
            return copied.model_copy(deep=True)
        except StorageBackendError:
            raise
        except Exception as exc:
            raise StorageBackendError(f"Firestore create_case failed: {exc}") from exc

    def get_case(self, case_id: str) -> CaseRecord | None:
        try:
            snap = self._doc_ref(case_id).get()
            if not snap.exists:
                return None
            return CaseRecord.model_validate(snap.to_dict())
        except StorageBackendError:
            raise
        except Exception as exc:
            raise StorageBackendError(f"Firestore get_case failed: {exc}") from exc

    def save_case(self, case: CaseRecord) -> CaseRecord:
        try:
            doc_ref = self._doc_ref(case.case_id)
            existing_snap = doc_ref.get()
            if not getattr(existing_snap, "exists", False):
                raise StorageBackendError(f"Case not found for update: {case.case_id}")
            old_hashes = self._extract_session_hashes(existing_snap.to_dict())

            copied = case.model_copy(deep=True)
            copied.updated_at = utc_now_iso()
            new_hashes = {s.token_hash for s in copied.sessions if s.token_hash}

            batch = self._db.batch()
            batch.set(doc_ref, copied.model_dump(mode="json"))
            for stale_hash in old_hashes - new_hashes:
                batch.delete(self._session_index_ref(stale_hash))
            for sess in copied.sessions:
                if sess.token_hash:
                    batch.set(
                        self._session_index_ref(sess.token_hash),
                        self._session_index_payload(copied.case_id, sess),
                    )
            batch.commit()
            return copied.model_copy(deep=True)
        except StorageBackendError:
            raise
        except Exception as exc:
            raise StorageBackendError(f"Firestore save_case failed: {exc}") from exc

    def delete_case(self, case_id: str) -> bool:
        try:
            case = self.get_case(case_id)
            if case is None:
                return False
            for doc in case.documents:
                self.delete_document_bytes(doc.storage_key)

            batch = self._db.batch()
            batch.delete(self._doc_ref(case_id))
            for sess in case.sessions:
                if sess.token_hash:
                    batch.delete(self._session_index_ref(sess.token_hash))
            batch.commit()
            return True
        except StorageBackendError:
            raise
        except Exception as exc:
            raise StorageBackendError(f"Firestore delete_case failed: {exc}") from exc

    def put_document_bytes(
        self,
        case_id: str,
        document_id: str,
        filename: str,
        data: bytes,
        content_type: str,
    ) -> str:
        safe_name = _safe_segment(Path(filename).name)
        blob_name = f"cases/{_safe_segment(case_id)}/documents/{_safe_segment(document_id)}/{safe_name}"
        try:
            blob = self._bucket.blob(blob_name)
            blob.upload_from_string(data, content_type=content_type)
            return blob_name
        except Exception as exc:
            raise StorageBackendError(f"GCS upload failed: {exc}") from exc

    def get_document_bytes(self, storage_key: str) -> bytes | None:
        try:
            blob = self._bucket.blob(storage_key)
            if not blob.exists():
                return None
            return blob.download_as_bytes()
        except Exception as exc:
            raise StorageBackendError(f"GCS download failed: {exc}") from exc

    def delete_document_bytes(self, storage_key: str) -> None:
        try:
            blob = self._bucket.blob(storage_key)
            if blob.exists():
                blob.delete()
        except Exception as exc:
            raise StorageBackendError(f"GCS delete failed: {exc}") from exc

    def find_session_by_token_hash(self, token_hash: str) -> CaseSession | None:
        if not token_hash:
            return None
        try:
            index_snap = self._session_index_ref(token_hash).get()
            if not index_snap.exists:
                return None
            index_data = index_snap.to_dict() or {}
            case_id = index_data.get("case_id")
            if not case_id:
                return None
            case = self.get_case(case_id)
            if case is None:
                return None
            for sess in case.sessions:
                if sess.token_hash == token_hash:
                    return sess.model_copy(deep=True)
            return None
        except StorageBackendError:
            raise
        except Exception as exc:
            raise StorageBackendError(
                f"Firestore session lookup failed: {exc}"
            ) from exc

    def revoke_session(self, case_id: str, token_hash: str) -> bool:
        try:
            case = self.get_case(case_id)
            if case is None:
                return False
            for sess in case.sessions:
                if sess.token_hash == token_hash:
                    sess.revoked_at = utc_now_iso()
                    self.save_case(case)
                    return True
            return False
        except Exception as exc:
            raise StorageBackendError(
                f"Firestore revoke_session failed: {exc}"
            ) from exc

    def append_audit_event(self, case_id: str, event: AuditEvent) -> AuditEvent:
        try:
            case = self.get_case(case_id)
            if case is None:
                raise StorageBackendError(
                    f"Cannot append audit event; unknown case: {case_id}"
                )
            copied = event.model_copy(deep=True)
            case.audit_events.append(copied)
            self.save_case(case)
            return copied
        except Exception as exc:
            raise StorageBackendError(
                f"Firestore append_audit_event failed: {exc}"
            ) from exc


def create_store(config: AppConfig) -> CaseStore:
    """Factory creating the explicitly configured CaseStore without silent fallback."""
    mode = config.effective_storage_mode
    if mode == "firestore_gcs":
        return FirestoreGcsCaseStore(
            firestore_database=config.firestore_database,
            gcs_bucket=config.gcs_bucket,
        )
    if mode == "local":
        return LocalJsonCaseStore(base_dir=config.resolve_local_storage_dir())
    return InMemoryCaseStore()


# ------------------------------------------------------------------------------
# Phase 3 Async Case Store Interface & Adapter over Sync CaseStore
# ------------------------------------------------------------------------------


@dataclass(frozen=True)
class StoredDocument:
    """Document metadata and bytes returned by the async store interface."""

    kind: str
    filename: str
    mime: str
    data: bytes
    size_bytes: int
    document_id: str = ""


@dataclass
class StoredCase:
    """Case snapshot returned by the async store interface."""

    case_id: str
    is_sample: bool = False
    status: str = CaseStatus.CREATED.value
    documents: dict[str, StoredDocument] = field(default_factory=dict)
    extraction: Extraction | None = None
    fallback: bool = False


@runtime_checkable
class AsyncCaseStore(Protocol):
    """Minimal async case store protocol (swappable to Firestore/GCS in Phase 8)."""

    async def create_case(self, is_sample: bool = False) -> StoredCase: ...

    async def get_case(self, case_id: str) -> StoredCase | None: ...

    async def add_document(
        self,
        case_id: str,
        kind: str,
        filename: str,
        mime: str,
        data: bytes,
    ) -> StoredDocument: ...

    async def get_document(self, case_id: str, kind: str) -> StoredDocument | None: ...

    async def save_extraction(
        self,
        case_id: str,
        extraction: Extraction,
        fallback: bool,
    ) -> StoredCase: ...

    async def set_status(self, case_id: str, status: str) -> StoredCase: ...


class MemoryStore:
    """Asyncio-safe case store adapter backed by the existing sync ``CaseStore``.

    Writes real ``CaseRecord`` / ``DocumentRecord`` / ``Extraction`` aggregates into
    the underlying ``CaseStore`` so cases and extractions remain visible to the
    existing synchronous ``/analyze`` pipeline.
    """

    def __init__(self, backend: CaseStore | None = None) -> None:
        self._backend: CaseStore = (
            backend if backend is not None else InMemoryCaseStore()
        )
        self._lock = asyncio.Lock()
        self._sample_flags: dict[str, bool] = {}

    def _to_stored_case(self, record: CaseRecord) -> StoredCase:
        docs: dict[str, StoredDocument] = {}
        for doc in record.documents:
            raw = self._backend.get_document_bytes(doc.storage_key) or b""
            docs[doc.doc_type.value] = StoredDocument(
                kind=doc.doc_type.value,
                filename=doc.original_filename,
                mime=doc.content_type,
                data=raw,
                size_bytes=doc.size_bytes,
                document_id=doc.document_id,
            )
        is_sample = self._sample_flags.get(
            record.case_id,
            bool(record.case_key or record.synthetic_badge),
        )
        return StoredCase(
            case_id=record.case_id,
            is_sample=is_sample,
            status=record.status.value,
            documents=docs,
            extraction=record.latest_extraction,
            fallback=(record.mode == ExecutionMode.demo_fallback),
        )

    async def create_case(self, is_sample: bool = False) -> StoredCase:
        async with self._lock:
            case_id = f"case_{uuid.uuid4().hex[:12]}"
            expires_at = (datetime.now(UTC) + timedelta(hours=24)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            record = CaseRecord(
                case_id=case_id,
                title="Sample Loan Cost Audit" if is_sample else "Loan Cost Audit",
                status=CaseStatus.CREATED,
                mode=ExecutionMode.live,
                synthetic_badge="SYNTHETIC — FOR DEMO" if is_sample else None,
                case_key="case_a" if is_sample else None,
                expires_at=expires_at,
            )
            created = self._backend.create_case(record)
            self._sample_flags[case_id] = is_sample
            return self._to_stored_case(created)

    async def get_case(self, case_id: str) -> StoredCase | None:
        async with self._lock:
            record = self._backend.get_case(case_id)
            if record is None:
                return None
            return self._to_stored_case(record)

    async def add_document(
        self,
        case_id: str,
        kind: str,
        filename: str,
        mime: str,
        data: bytes,
    ) -> StoredDocument:
        doc_type = DocumentType(kind)
        async with self._lock:
            record = self._backend.get_case(case_id)
            if record is None:
                raise KeyError(f"Unknown case: {case_id}")
            doc_id = f"doc_{uuid.uuid4().hex[:10]}"
            raw = bytes(data)
            storage_key = self._backend.put_document_bytes(
                case_id=case_id,
                document_id=doc_id,
                filename=filename,
                data=raw,
                content_type=mime,
            )
            doc_record = DocumentRecord(
                document_id=doc_id,
                doc_type=doc_type,
                original_filename=filename,
                content_type=mime,
                size_bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
                storage_backend=self._backend.storage_mode,
                storage_key=storage_key,
            )
            record.documents = [d for d in record.documents if d.doc_type != doc_type]
            record.documents.append(doc_record)
            if record.status == CaseStatus.CREATED:
                record.status = CaseStatus.DOCUMENTS_UPLOADED
            self._backend.save_case(record)
            return StoredDocument(
                kind=doc_type.value,
                filename=filename,
                mime=mime,
                data=raw,
                size_bytes=len(raw),
                document_id=doc_id,
            )

    async def get_document(self, case_id: str, kind: str) -> StoredDocument | None:
        async with self._lock:
            record = self._backend.get_case(case_id)
            if record is None:
                return None
            for doc in record.documents:
                if doc.doc_type.value == kind:
                    raw = self._backend.get_document_bytes(doc.storage_key) or b""
                    return StoredDocument(
                        kind=doc.doc_type.value,
                        filename=doc.original_filename,
                        mime=doc.content_type,
                        data=raw,
                        size_bytes=doc.size_bytes,
                        document_id=doc.document_id,
                    )
            return None

    async def save_extraction(
        self,
        case_id: str,
        extraction: Extraction,
        fallback: bool,
    ) -> StoredCase:
        async with self._lock:
            record = self._backend.get_case(case_id)
            if record is None:
                raise KeyError(f"Unknown case: {case_id}")
            next_version = (
                (record.latest_extraction.extraction_version + 1)
                if record.latest_extraction
                else 1
            )
            copied = extraction.model_copy(
                update={"extraction_version": next_version}, deep=True
            )
            record.extractions.append(copied)
            record.mode = (
                ExecutionMode.demo_fallback if fallback else ExecutionMode.live
            )
            record.status = CaseStatus.EXTRACTED
            saved = self._backend.save_case(record)
            return self._to_stored_case(saved)

    async def set_status(self, case_id: str, status: str) -> StoredCase:
        async with self._lock:
            record = self._backend.get_case(case_id)
            if record is None:
                raise KeyError(f"Unknown case: {case_id}")
            record.status = CaseStatus(status)
            saved = self._backend.save_case(record)
            return self._to_stored_case(saved)


_ASYNC_STORE_SINGLETON: AsyncCaseStore | None = None
_ASYNC_STORE_MODE: str | None = None


def reset_async_store() -> None:
    """Reset the cached async store singleton (intended for test isolation)."""
    global _ASYNC_STORE_SINGLETON, _ASYNC_STORE_MODE
    _ASYNC_STORE_SINGLETON = None
    _ASYNC_STORE_MODE = None


def get_store() -> AsyncCaseStore:
    """Return the cached singleton async case store configured by ``STORE`` / ``STORAGE_MODE``.

    - ``memory`` / ``local``: cached ``MemoryStore`` wrapping the configured sync ``CaseStore``.
    - ``firestore`` / ``gcp`` / ``firestore_gcs``: constructs ``FirestoreGcsCaseStore``
      and fails closed with ``StorageBackendError`` if config or GCP dependencies are missing.
      Never silently falls back to in-memory storage.
    """
    global _ASYNC_STORE_SINGLETON, _ASYNC_STORE_MODE
    store_env = os.getenv("STORE", "").strip().lower()
    cfg = get_config()
    selected = store_env or cfg.storage_mode.lower()
    canonical = (
        "firestore_gcs"
        if selected in {"firestore", "gcp", "firestore_gcs"}
        else selected
    )

    if canonical not in {"memory", "local", "firestore_gcs"}:
        raise ValueError(f"Unsupported storage mode: {selected!r}")

    if _ASYNC_STORE_SINGLETON is not None and _ASYNC_STORE_MODE == canonical:
        return _ASYNC_STORE_SINGLETON

    if canonical == "firestore_gcs":
        backend: CaseStore = FirestoreGcsCaseStore(
            firestore_database=cfg.firestore_database,
            gcs_bucket=cfg.gcs_bucket,
        )
    elif canonical == "local":
        backend = LocalJsonCaseStore(base_dir=cfg.resolve_local_storage_dir())
    else:
        from app.dependencies import get_store as get_sync_store

        backend = get_sync_store(cfg)

    _ASYNC_STORE_SINGLETON = MemoryStore(backend=backend)
    _ASYNC_STORE_MODE = canonical
    return _ASYNC_STORE_SINGLETON
