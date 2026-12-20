"""Mocked unit tests for BLK-03 (FirestoreGcsCaseStore sessions_index), BLK-05 (get_store), and SEC-02 (path containment).

NOTE: All GCP/Firestore/GCS tests in this file are **mocked — not live cloud**.
No real GCP credentials, network calls, or gcloud invocations are used.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
from app.config import clear_config_cache
from app.schemas import CaseRecord, CaseSession, DocumentRecord, DocumentType
from app.store import (
    FirestoreGcsCaseStore,
    LocalJsonCaseStore,
    MemoryStore,
    StorageBackendError,
    get_store,
    reset_async_store,
)

# ---------------------------------------------------------------------------
# In-memory fake Firestore + GCS (MOCKED — NOT LIVE CLOUD)
# ---------------------------------------------------------------------------


class _FakeSnapshot:
    def __init__(self, doc_id: str, data: dict[str, Any] | None) -> None:
        self.id = doc_id
        self._data = copy.deepcopy(data) if data is not None else None
        self.exists = self._data is not None

    def to_dict(self) -> dict[str, Any] | None:
        return copy.deepcopy(self._data) if self._data is not None else None


class _FakeDocumentRef:
    def __init__(self, db: _FakeFirestoreClient, collection: str, doc_id: str) -> None:
        self._db = db
        self._collection = collection
        self.id = doc_id

    def get(self) -> _FakeSnapshot:
        col = self._db._data.get(self._collection, {})
        return _FakeSnapshot(self.id, col.get(self.id))

    def set(self, data: dict[str, Any]) -> None:
        self._db._data.setdefault(self._collection, {})[self.id] = copy.deepcopy(data)

    def delete(self) -> None:
        self._db._data.get(self._collection, {}).pop(self.id, None)


class _FakeCollectionRef:
    def __init__(self, db: _FakeFirestoreClient, name: str) -> None:
        self._db = db
        self._name = name

    def document(self, doc_id: str) -> _FakeDocumentRef:
        return _FakeDocumentRef(self._db, self._name, doc_id)


class _FakeWriteBatch:
    def __init__(self, db: _FakeFirestoreClient) -> None:
        self._db = db
        self._ops: list[tuple[str, _FakeDocumentRef, dict[str, Any] | None]] = []

    def set(self, ref: _FakeDocumentRef, data: dict[str, Any]) -> None:
        self._ops.append(("set", ref, copy.deepcopy(data)))

    def delete(self, ref: _FakeDocumentRef) -> None:
        self._ops.append(("delete", ref, None))

    def commit(self) -> None:
        self._db.commit_count += 1
        if self._db.fail_next_commit:
            self._db.fail_next_commit = False
            raise RuntimeError("Simulated Firestore batch commit failure")
        for op, ref, payload in self._ops:
            if op == "set" and payload is not None:
                ref.set(payload)
            elif op == "delete":
                ref.delete()


class _FakeFirestoreClient:
    def __init__(self) -> None:
        self._data: dict[str, dict[str, dict[str, Any]]] = {
            "cases": {},
            "sessions_index": {},
        }
        self.commit_count = 0
        self.fail_next_commit = False

    def collection(self, name: str) -> _FakeCollectionRef:
        return _FakeCollectionRef(self, name)

    def batch(self) -> _FakeWriteBatch:
        return _FakeWriteBatch(self)


class _FakeBlob:
    def __init__(self, bucket: _FakeBucket, name: str) -> None:
        self._bucket = bucket
        self.name = name

    def upload_from_string(self, data: bytes, content_type: str = "") -> None:
        self._bucket._blobs[self.name] = bytes(data)

    def exists(self) -> bool:
        return self.name in self._bucket._blobs

    def download_as_bytes(self) -> bytes:
        return self._bucket._blobs[self.name]

    def delete(self) -> None:
        self._bucket._blobs.pop(self.name, None)


class _FakeBucket:
    def __init__(self, name: str) -> None:
        self.name = name
        self._blobs: dict[str, bytes] = {}

    def blob(self, name: str) -> _FakeBlob:
        return _FakeBlob(self, name)


class _FakeStorageClient:
    def __init__(self) -> None:
        self._buckets: dict[str, _FakeBucket] = {}

    def bucket(self, name: str) -> _FakeBucket:
        if name not in self._buckets:
            self._buckets[name] = _FakeBucket(name)
        return self._buckets[name]


def _make_store() -> tuple[
    FirestoreGcsCaseStore, _FakeFirestoreClient, _FakeStorageClient
]:
    db = _FakeFirestoreClient()
    storage = _FakeStorageClient()
    store = FirestoreGcsCaseStore(
        firestore_database="(default)",
        gcs_bucket="mock-ttc-bucket",
        firestore_client=db,
        storage_client=storage,
    )
    return store, db, storage


def _make_case(
    case_id: str = "case_001", sessions: list[CaseSession] | None = None
) -> CaseRecord:
    return CaseRecord(
        case_id=case_id,
        title="Mocked GCP Loan Case",
        expires_at="2027-01-01T00:00:00Z",
        sessions=sessions or [],
    )


def _make_session(
    session_id: str = "sess_1",
    case_id: str = "case_001",
    token_hash: str = "hash_aaa",
    expires_at: str = "2027-01-01T00:00:00Z",
    revoked_at: str | None = None,
) -> CaseSession:
    return CaseSession(
        session_id=session_id,
        case_id=case_id,
        token_hash=token_hash,
        expires_at=expires_at,
        revoked_at=revoked_at,
    )


# ---------------------------------------------------------------------------
# BLK-03: 10 mocked scenarios for FirestoreGcsCaseStore sessions_index
# ---------------------------------------------------------------------------


def test_blk03_01_create_case_writes_sessions_index_atomically() -> None:
    store, db, _ = _make_store()
    sess = _make_session()
    case = _make_case(sessions=[sess])

    store.create_case(case)

    assert db.commit_count == 1
    assert "case_001" in db._data["cases"]
    idx = db._data["sessions_index"].get("hash_aaa")
    assert idx == {
        "token_hash": "hash_aaa",
        "case_id": "case_001",
        "session_id": "sess_1",
        "expires_at": "2027-01-01T00:00:00Z",
        "revoked_at": None,
    }


def test_blk03_02_find_session_by_token_hash_returns_session() -> None:
    store, _, _ = _make_store()
    store.create_case(_make_case(sessions=[_make_session(token_hash="hash_find")]))

    found = store.find_session_by_token_hash("hash_find")
    assert found is not None
    assert found.session_id == "sess_1"
    assert found.case_id == "case_001"
    assert found.token_hash == "hash_find"


def test_blk03_03_find_session_missing_or_empty_returns_none() -> None:
    store, _, _ = _make_store()
    assert store.find_session_by_token_hash("nonexistent") is None
    assert store.find_session_by_token_hash("") is None


def test_blk03_04_find_session_orphaned_index_returns_none() -> None:
    store, db, _ = _make_store()
    db._data["sessions_index"]["hash_orphan"] = {
        "token_hash": "hash_orphan",
        "case_id": "case_deleted",
        "session_id": "sess_orphan",
        "expires_at": "2027-01-01T00:00:00Z",
        "revoked_at": None,
    }
    assert store.find_session_by_token_hash("hash_orphan") is None


def test_blk03_05_save_case_updates_and_adds_sessions_index() -> None:
    store, db, _ = _make_store()
    case = _make_case(sessions=[_make_session(session_id="s1", token_hash="h1")])
    store.create_case(case)

    case.sessions.append(_make_session(session_id="s2", token_hash="h2"))
    case.sessions[0].expires_at = "2028-01-01T00:00:00Z"
    store.save_case(case)

    assert db.commit_count == 2
    assert db._data["sessions_index"]["h1"]["expires_at"] == "2028-01-01T00:00:00Z"
    assert db._data["sessions_index"]["h2"]["session_id"] == "s2"


def test_blk03_06_save_case_removes_stale_sessions_index_entries() -> None:
    store, db, _ = _make_store()
    case = _make_case(
        sessions=[
            _make_session(session_id="s1", token_hash="h_old"),
            _make_session(session_id="s2", token_hash="h_keep"),
        ]
    )
    store.create_case(case)

    case.sessions = [_make_session(session_id="s2", token_hash="h_keep")]
    store.save_case(case)

    assert "h_old" not in db._data["sessions_index"]
    assert "h_keep" in db._data["sessions_index"]


def test_blk03_07_revoke_session_updates_case_and_sessions_index() -> None:
    store, db, _ = _make_store()
    store.create_case(_make_case(sessions=[_make_session(token_hash="h_rev")]))

    ok = store.revoke_session("case_001", "h_rev")
    assert ok is True

    idx = db._data["sessions_index"]["h_rev"]
    assert idx["revoked_at"] is not None
    found = store.find_session_by_token_hash("h_rev")
    assert found is not None
    assert found.revoked_at == idx["revoked_at"]


def test_blk03_08_delete_case_cleans_blobs_case_and_sessions_index() -> None:
    store, db, storage = _make_store()
    key = store.put_document_bytes(
        "case_001", "doc_1", "kfs.pdf", b"%PDF-1.4", "application/pdf"
    )
    case = _make_case(
        sessions=[
            _make_session(session_id="s1", token_hash="h1"),
            _make_session(session_id="s2", token_hash="h2"),
        ]
    )
    case.documents.append(
        DocumentRecord(
            document_id="doc_1",
            doc_type=DocumentType.kfs,
            original_filename="kfs.pdf",
            content_type="application/pdf",
            size_bytes=8,
            sha256="abc",
            storage_backend="firestore_gcs",
            storage_key=key,
        )
    )
    store.create_case(case)

    assert store.delete_case("case_001") is True
    assert "case_001" not in db._data["cases"]
    assert "h1" not in db._data["sessions_index"]
    assert "h2" not in db._data["sessions_index"]
    assert store.get_document_bytes(key) is None
    assert storage.bucket("mock-ttc-bucket")._blobs == {}
    assert store.delete_case("case_001") is False


def test_blk03_09_duplicate_create_case_is_deterministic_and_cleans_stale() -> None:
    store, db, _ = _make_store()
    store.create_case(
        _make_case(sessions=[_make_session(session_id="s1", token_hash="h_first")])
    )
    store.create_case(
        _make_case(sessions=[_make_session(session_id="s2", token_hash="h_second")])
    )

    assert "h_first" not in db._data["sessions_index"]
    assert "h_second" in db._data["sessions_index"]
    assert store.find_session_by_token_hash("h_first") is None
    found = store.find_session_by_token_hash("h_second")
    assert found is not None
    assert found.session_id == "s2"


def test_blk03_10_batch_commit_failure_raises_cleanly_without_partial_write() -> None:
    store, db, _ = _make_store()
    db.fail_next_commit = True

    with pytest.raises(
        StorageBackendError, match="Simulated Firestore batch commit failure"
    ):
        store.create_case(_make_case(sessions=[_make_session(token_hash="h_fail")]))

    # Neither cases nor sessions_index should contain partial data
    assert "case_001" not in db._data["cases"]
    assert "h_fail" not in db._data["sessions_index"]


def test_blk03_save_missing_case_raises_storage_backend_error() -> None:
    store, _, _ = _make_store()
    with pytest.raises(StorageBackendError, match="Case not found for update"):
        store.save_case(_make_case(case_id="case_missing"))


# ---------------------------------------------------------------------------
# BLK-05: Async get_store() selection, singleton, and fail-closed behavior
# ---------------------------------------------------------------------------


def test_blk05_memory_singleton_and_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_async_store()
    clear_config_cache()
    monkeypatch.delenv("STORE", raising=False)
    monkeypatch.setenv("STORAGE_MODE", "memory")

    s1 = get_store()
    s2 = get_store()
    assert isinstance(s1, MemoryStore)
    assert s1 is s2

    reset_async_store()
    s3 = get_store()
    assert s3 is not s1

    reset_async_store()
    clear_config_cache()


@pytest.mark.parametrize("mode", ["firestore", "gcp", "firestore_gcs"])
def test_blk05_gcp_modes_fail_closed_without_bucket(
    monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    reset_async_store()
    clear_config_cache()
    monkeypatch.setenv("STORE", mode)
    monkeypatch.setenv("GCS_BUCKET", "")

    with pytest.raises(StorageBackendError, match="GCS_BUCKET"):
        get_store()

    reset_async_store()
    clear_config_cache()


def test_blk05_gcp_mode_does_not_return_stale_memory_singleton(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_async_store()
    clear_config_cache()
    monkeypatch.delenv("STORE", raising=False)
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("GCS_BUCKET", "")

    mem = get_store()
    assert isinstance(mem, MemoryStore)

    monkeypatch.setenv("STORE", "firestore")
    with pytest.raises(StorageBackendError, match="GCS_BUCKET"):
        get_store()

    reset_async_store()
    clear_config_cache()


def test_blk05_gcp_mode_constructs_and_caches_with_mocked_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_async_store()
    clear_config_cache()
    monkeypatch.setenv("STORE", "firestore")
    monkeypatch.setenv("GCS_BUCKET", "mock-ttc-bucket")

    fake_db = _FakeFirestoreClient()
    fake_storage = _FakeStorageClient()
    calls = 0

    def _fake_ctor(firestore_database: str, gcs_bucket: str) -> FirestoreGcsCaseStore:
        nonlocal calls
        calls += 1
        return FirestoreGcsCaseStore(
            firestore_database=firestore_database,
            gcs_bucket=gcs_bucket,
            firestore_client=fake_db,
            storage_client=fake_storage,
        )

    monkeypatch.setattr("app.store.FirestoreGcsCaseStore", _fake_ctor)

    s1 = get_store()
    s2 = get_store()
    assert isinstance(s1, MemoryStore)
    assert s1 is s2
    assert calls == 1

    reset_async_store()
    clear_config_cache()


def test_blk05_unsupported_store_mode_raises_value_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_async_store()
    clear_config_cache()
    monkeypatch.setenv("STORE", "sqlite_nonexistent")

    with pytest.raises(ValueError, match="Unsupported storage mode"):
        get_store()

    reset_async_store()
    clear_config_cache()


# ---------------------------------------------------------------------------
# SEC-02: LocalJsonCaseStore path containment (is_relative_to)
# ---------------------------------------------------------------------------


def test_sec02_local_store_allows_normal_key_and_blocks_traversal(
    tmp_path: Path,
) -> None:
    base = tmp_path / "store"
    sibling = tmp_path / "store_evil"
    sibling.mkdir(parents=True)
    secret_file = sibling / "secret.txt"
    secret_file.write_bytes(b"TOP_SECRET")

    store = LocalJsonCaseStore(base_dir=base)
    valid_key = store.put_document_bytes(
        "c1", "d1", "doc.pdf", b"hello", "application/pdf"
    )
    assert store.get_document_bytes(valid_key) == b"hello"

    # Sibling-prefix attack: "../store_evil/secret.txt" passes naive str.startswith(str(base))
    with pytest.raises(StorageBackendError, match="path traversal"):
        store.get_document_bytes("../store_evil/secret.txt")

    # Classic parent traversal attack
    with pytest.raises(StorageBackendError, match="path traversal"):
        store.get_document_bytes("../../etc/passwd")

    # Delete must NOT unlink sibling file
    store.delete_document_bytes("../store_evil/secret.txt")
    assert secret_file.exists()
    assert secret_file.read_bytes() == b"TOP_SECRET"

    # Delete of valid key still works
    store.delete_document_bytes(valid_key)
    assert store.get_document_bytes(valid_key) is None
