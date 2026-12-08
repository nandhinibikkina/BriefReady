from typing import List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field, field_validator

UserRole = Literal["freelancer", "client"]
AvailabilityType = Literal["available", "part_time", "busy", "unavailable"]


class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    role: UserRole

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v
    # Client fields
    company: Optional[str] = Field(default="", max_length=120)
    # Freelancer fields
    title: Optional[str] = Field(default="", max_length=120)
    skills: List[str] = Field(default_factory=list)
    experience: Optional[str] = Field(default="", max_length=120)
    experience_years: int = Field(default=0, ge=0, le=60)
    portfolio_url: Optional[str] = Field(default="", max_length=300)
    availability: AvailabilityType = "available"
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=100000)
    daily_working_hours: float = Field(default=6.0, ge=1.0, le=16.0)
    bio: Optional[str] = Field(default="", max_length=2000)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, v: object) -> object:
        if isinstance(v, str):
            return v.strip().lower()
        return v


class UserUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    company: Optional[str] = Field(default=None, max_length=120)
    title: Optional[str] = Field(default=None, max_length=120)
    skills: Optional[List[str]] = None
    experience: Optional[str] = Field(default=None, max_length=120)
    experience_years: Optional[int] = Field(default=None, ge=0, le=60)
    portfolio_url: Optional[str] = Field(default=None, max_length=300)
    availability: Optional[AvailabilityType] = None
    hourly_rate: Optional[float] = Field(default=None, gt=0, le=100000)
    daily_working_hours: Optional[float] = Field(default=None, ge=1.0, le=16.0)
    bio: Optional[str] = Field(default=None, max_length=2000)


class PasswordChange(BaseModel):
    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=128)


class UserOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    role: UserRole
    company: str = ""
    title: str = ""
    skills: List[str] = Field(default_factory=list)
    experience: str = ""
    experience_years: int = 0
    portfolio_url: str = ""
    availability: AvailabilityType = "available"
    hourly_rate: Optional[float] = None
    daily_working_hours: float = 6.0
    bio: str = ""
    created_at: str
    updated_at: str


class FreelancerPublicOut(BaseModel):
    id: str
    name: str
    email: EmailStr
    title: str = ""
    skills: List[str] = Field(default_factory=list)
    experience: str = ""
    experience_years: int = 0
    portfolio_url: str = ""
    availability: AvailabilityType = "available"
    hourly_rate: Optional[float] = None
    daily_working_hours: float = 6.0
    bio: str = ""
    avatar_url: str = ""
    primary_domain: str = ""
    primary_domain_slug: str = ""
    domains: List[str] = Field(default_factory=list)
    matched_domain_skills: List[str] = Field(default_factory=list)
    matches_selected_category: bool = False
    completed_projects_count: int = 0
    active_projects_count: int = 0
    created_at: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
