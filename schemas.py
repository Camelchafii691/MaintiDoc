from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TicketInput(StrictModel):
    equipment_id: str = Field(min_length=1, max_length=80, pattern=r"^[A-Z0-9_-]+$")
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=5, max_length=6000)


class ApprovalInput(StrictModel):
    revision: str = Field(min_length=1, max_length=80)
    confirmed: Literal[True]

    @field_validator("confirmed", mode="before")
    @classmethod
    def confirmation_explicite(cls, valeur):
        if valeur is not True:
            raise ValueError("Une confirmation booléenne explicite est requise.")
        return valeur


class Citation(StrictModel):
    document: str
    page: int = Field(ge=1)
    type: str
    extrait: str


class ReponseDocumentaire(StrictModel):
    reponse: str
    citations: list[Citation] = Field(default_factory=list)
    incertitudes: list[str] = Field(default_factory=list)
    clarification: str | None = None
    outils: list[str] = Field(default_factory=list)
    brouillon: dict | None = None


class GenerationDocumentaire(StrictModel):
    """Le modèle cite uniquement les identifiants fournis par le serveur."""
    reponse: str = Field(min_length=1, max_length=1800, description="Réponse publique concise en français, sans raisonnement intermédiaire.")
    sources: list[int] = Field(description="Identifiants source_id entiers soutenant la réponse ; liste vide seulement si aucune source ne convient.")
    incertitudes: list[str] = Field(default_factory=list)
    clarification: str | None = None
