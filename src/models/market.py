from pydantic import BaseModel


class Market(BaseModel):
    id: str
    provider: str
    question: str
    probability: float
    updated_at: str
