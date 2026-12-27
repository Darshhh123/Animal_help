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


class DoctorLogin(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=80)


class UserRegistration(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    phone: str = Field(default="", max_length=30)


class UserLogin(BaseModel):
    email: str = Field(min_length=3, max_length=120)
    password: str = Field(min_length=1, max_length=128)


class DoctorProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=80)
    email: str = Field(min_length=3, max_length=120)
    phone: str = Field(default="", max_length=30)
    specialty: str = Field(min_length=2, max_length=80)
    clinic_name: str = Field(min_length=2, max_length=80)
    open_time: str = Field(min_length=4, max_length=5)
    close_time: str = Field(min_length=4, max_length=5)
    new_password: str | None = Field(default=None, max_length=80)


class AppointmentCreate(BaseModel):
    pet_type: str
    pet_name: str
    service: str
    appointment_date: str
    appointment_time: str
    owner_name: str = ""
