"""
Pydantic models.

Split into two groups:
    - API contracts: request/response bodies for the FastAPI endpoints
    - Tool arg schemas: strict input schemas passed to LangChain's tool
      decorator so the LLM gets validated, well-documented arguments
"""

from typing import Literal, Optional

from pydantic import BaseModel, Field

from persistence.models import ComplaintStatus, UpdateMode

# --------------------------------------------------------------------------
# API contracts
# --------------------------------------------------------------------------


class ChatRequest(BaseModel):
    user_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    reply: str


class ComplaintResponse(BaseModel):
    complaint_number: str
    user_id: str
    description: str
    status: ComplaintStatus
    created_at: str
    updated_at: str


# --------------------------------------------------------------------------
# Tool argument schemas (LLM-facing)
# --------------------------------------------------------------------------


class SearchServicesArgs(BaseModel):
    query: str = Field(..., description="Natural-language question about company services, policies, or FAQs")


class RegisterComplaintArgs(BaseModel):
    description: str = Field(..., description="Full description of the customer's complaint")


class CheckComplaintStatusArgs(BaseModel):
    complaint_number: str = Field(..., description="The complaint number to look up")


class RetrievePastContextArgs(BaseModel):
    query: str = Field(..., description="What to semantically search for in the user's past conversations")


class ListMyComplaintsArgs(BaseModel):
    status: Optional[ComplaintStatus] = Field(
        default=None, description="Optional filter: only complaints with this status"
    )
    description_contains: Optional[str] = Field(
        default=None, description="Optional filter: substring/keyword to match in the description"
    )


class UpdateComplaintDescriptionArgs(BaseModel):
    complaint_number: str = Field(..., description="The complaint number to update")
    new_text: str = Field(..., description="The new text to append, or the full replacement text")
    mode: Literal["append", "replace"] = Field(
        default="append",
        description=(
            "'append' (default) adds new_text to the existing description without losing anything. "
            "'replace' fully overwrites the description — only use this on the user's explicit request, "
            "and confirm with them first since the old text is superseded (though still recoverable via "
            "audit history)."
        ),
    )
