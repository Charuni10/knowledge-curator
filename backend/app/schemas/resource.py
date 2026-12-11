from pydantic import BaseModel, ConfigDict, Field, model_validator


class AddResourceRequest(BaseModel):
    """Either `url` (blog/YouTube, auto-classified) or `text` + `title` (manual paste,
    e.g. a LinkedIn post) must be given."""

    url: str | None = None
    text: str | None = None
    title: str | None = None

    @model_validator(mode="after")
    def check_one_source(self):
        if not self.url and not self.text:
            raise ValueError("either 'url' or 'text' must be provided")
        return self


class ResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    url: str
    source_type: str
    title: str | None
    summary: str | None
    key_points: list[str]
    category: str | None
    is_new_category: bool

    @model_validator(mode="before")
    @classmethod
    def parse_key_points(cls, data):
        import json

        if hasattr(data, "key_points"):
            raw = data.key_points
            points = json.loads(raw) if raw else []
            return {
                "id": data.id,
                "url": data.url,
                "source_type": data.source_type,
                "title": data.title,
                "summary": data.summary,
                "key_points": points,
                "category": data.category,
                "is_new_category": data.is_new_category,
            }
        return data


class UpdateCategoryRequest(BaseModel):
    category: str = Field(..., min_length=1, max_length=255)


class StudyPathTopic(BaseModel):
    topic: str
    resources: list[ResourceResponse]


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    resource_id: str | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class AskResponse(BaseModel):
    text: str
    sources: list[ResourceResponse]
