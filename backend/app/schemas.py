from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = Field(default=None, max_length=100)


class DocumentSource(BaseModel):
    filename: str
    page_number: int


class ChatResponse(BaseModel):
    answer: str
    sources: list[DocumentSource] = Field(default_factory=list)
    used_rag: bool
    intent: str
    action_status: str
    # Kept for clients using the original chat response contract.
    reply: str
    activity: list[dict[str, str]] = Field(default_factory=list)
    tools_used: list[str] = Field(default_factory=list)


class AppointmentCreate(BaseModel):
    pet_type: str
    pet_name: str
    service: str
    appointment_date: str
    appointment_time: str
    owner_name: str
