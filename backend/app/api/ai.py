from typing import Annotated

from fastapi import Depends, Query

from app.api.deps import DB, WriteUser
from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import ErrorDTO
from app.integrations.ai import AIAdapter
from app.repositories.training import TrainingRepository
from app.schemas.ai import AIAnswerDTO, AIRequestDTO
from app.schemas.training import BaseListQuery
from app.services.ai_service import AIService


router = api_router()


def get_ai_adapter() -> AIAdapter:
    return AIAdapter(get_settings())


@router.post("/ai/answer", response_model=AIAnswerDTO, responses={
    503: {"model": ErrorDTO, "description": "Помощник или хранилище временно недоступны"},
})
async def answer_route(dto: AIRequestDTO, ctx: WriteUser, db: DB, query: Annotated[BaseListQuery, Query()],
                       adapter: Annotated[AIAdapter, Depends(get_ai_adapter)]):
    return await AIService(TrainingRepository(db), adapter).answer(ctx, dto)
