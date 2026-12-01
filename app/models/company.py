"""Company domain input and field labels."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field, field_validator


COMPANY_FIELD_LABELS = {
    "company_name": "Raison sociale",
    "legal_form": "Forme juridique",
    "ice": "ICE",
    "tax_identifier": "Identifiant fiscal (IF)",
    "commercial_register": "Registre de commerce (RC)",
    "professional_tax": "Taxe professionnelle (TP)",
    "address": "Adresse",
    "city": "Ville",
    "fiscal_year_start": "Début de l’exercice comptable",
}


class CompanyInput(BaseModel):
    company_name: str = Field(max_length=200)
    legal_form: str = Field(max_length=100)
    ice: str | None = Field(default=None, max_length=100)
    tax_identifier: str | None = Field(default=None, max_length=100)
    commercial_register: str | None = Field(default=None, max_length=100)
    professional_tax: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=120)
    fiscal_year_start: date

    @field_validator("company_name", "legal_form")
    @classmethod
    def required_text_must_not_be_blank(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Ce champ est obligatoire.")
        return normalized

    @field_validator("ice", "tax_identifier", "commercial_register", "professional_tax")
    @classmethod
    def identifiers_remain_verbatim_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return None if not value.strip() else value

    @field_validator("address", "city")
    @classmethod
    def optional_contact_text_is_trimmed(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None
