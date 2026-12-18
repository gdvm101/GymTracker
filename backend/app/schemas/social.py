from pydantic import AwareDatetime, BaseModel


class AchievementDTO(BaseModel):
    code: str
    title: str
    awarded_at: AwareDatetime
