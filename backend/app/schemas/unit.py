from pydantic import BaseModel, ConfigDict, Field


class TopicCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    estimated_minutes: int = Field(default=45, ge=10, le=480)
    difficulty: int = Field(default=2, ge=1, le=3, description="1 easy, 2 medium, 3 hard")


class TopicUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    estimated_minutes: int | None = Field(default=None, ge=10, le=480)
    difficulty: int | None = Field(default=None, ge=1, le=3)
    # Set by hand for now. Once PYQ upload exists this becomes calculated from the matched questions.
    pyq_score: float | None = Field(default=None, ge=0)


class TopicRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    unit_id: int
    title: str
    description: str | None
    estimated_minutes: int
    difficulty: int
    pyq_score: float
    order: int


class UnitCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    number: int | None = Field(default=None, ge=1, description="Defaults to the next unit number")
    topics: list[TopicCreate] = Field(default_factory=list)


class UnitUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    number: int | None = Field(default=None, ge=1)


class UnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    number: int
    title: str
    order: int
    topics: list[TopicRead]


class ReorderRequest(BaseModel):
    """Every id of the list being reordered, in the new order."""

    ids: list[int] = Field(min_length=1, max_length=500)
