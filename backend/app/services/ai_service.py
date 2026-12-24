import json

from anyio import to_thread

from app.integrations.ai import AIAdapter
from app.repositories.training import TrainingRepository
from app.schemas.ai import AIAnswerDTO, AIRequestDTO, HistoryRequest, TextRequest
from app.schemas.auth import AuthContext


class AIService:
    def __init__(self, training: TrainingRepository, adapter: AIAdapter):
        self.training = training
        self.adapter = adapter

    def _message(self, ctx: AuthContext, dto: AIRequestDTO) -> str:
        request = dto.root
        # Release the session lock and DB connection before waiting for the provider.
        with self.training.transaction():
            if isinstance(request, TextRequest):
                return request.text
            if isinstance(request, HistoryRequest):
                data = request.model_dump(mode="json", exclude={"mode"}, exclude_none=True)
                data["workouts"] = self.training.history_context(ctx.user_id, request.date_from, request.date_to)
            else:
                data = request.model_dump(exclude={"mode"}, exclude_defaults=True)
        return json.dumps(data, ensure_ascii=False)

    async def answer(self, ctx: AuthContext, dto: AIRequestDTO) -> AIAnswerDTO:
        message = await to_thread.run_sync(self._message, ctx, dto)
        text = await self.adapter.generate(dto.root.mode, message)
        return AIAnswerDTO(mode=dto.root.mode, text=text)
