"""Register official documents: check each file's fingerprint, then save its details."""

import hashlib
from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from payguard.db.repository import get_or_create_kb_document


class ManifestEntry(BaseModel):
    """One document listed in manifest.yaml."""

    model_config = ConfigDict(extra="forbid")  # a misspelled field name is an error

    title: str
    award_code: str = Field(pattern=r"^MA\d{6}$")
    source_url: str = Field(pattern=r"^https://")
    version: str
    effective_from: date
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    file: str


class FileChangedError(Exception):
    """The file on disk is not the one described in the manifest."""


def load_manifest(path: Path) -> list[ManifestEntry]:
    """Read manifest.yaml and check every field."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [ManifestEntry.model_validate(entry) for entry in data["documents"]]


def file_sha256(path: Path) -> str:
    """The file's fingerprint, the same as Get-FileHash but in lower case."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register_all(session: Session, manifest_path: Path) -> list[tuple[str, bool]]:
    """Register every document. Returns each title, and True if it was new."""
    results = []
    for entry in load_manifest(manifest_path):
        path = manifest_path.parent / entry.file
        if file_sha256(path) != entry.sha256:
            raise FileChangedError(f"{path} does not match the sha256 in {manifest_path.name}")
        document, created = get_or_create_kb_document(
            session,
            title=entry.title,
            award_code=entry.award_code,
            source_url=entry.source_url,
            version=entry.version,
            effective_from=entry.effective_from,
            sha256=entry.sha256,
            file_path=path.as_posix(),
        )
        results.append((document.title, created))
    return results
