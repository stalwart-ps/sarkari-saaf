from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page: int = Field(ge=1)
    quote: str = Field(min_length=1, max_length=300)


class EvidenceField(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str | int | float | bool | None
    raw: str | None
    evidence: Evidence | None


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fields: dict[str, EvidenceField]


class DocumentType(StrEnum):
    NEW_NOTIFICATION = "new_notification"
    CORRIGENDUM = "corrigendum"
    ADMIT_CARD_NOTICE = "admit_card_notice"
    ANSWER_KEY_NOTICE = "answer_key_notice"
    RESULT_NOTICE = "result_notice"
    OTHER = "other"


class ClassificationResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document_type: DocumentType
    organization: EvidenceField
    recruitment_name: EvidenceField
    cycle: EvidenceField
    advertisement_number: EvidenceField
