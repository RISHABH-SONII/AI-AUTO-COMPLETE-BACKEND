from pydantic import BaseModel, Field


class AutocompleteRequest(BaseModel):
    text: str
    context: list[str] = Field(default_factory=list)
