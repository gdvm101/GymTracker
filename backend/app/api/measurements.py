from app.api.deps import DB, WriteUser
from app.api.router import api_router
from app.schemas.auth import BodyWeightDTO, BodyWeightInputDTO, BodyWeightPatchDTO
from app.schemas.training import RecordId
from app.services.profile_service import ProfileService


router = api_router()


@router.post("/body-weight", status_code=201, response_model=BodyWeightDTO)
def add_weight_route(dto: BodyWeightInputDTO, ctx: WriteUser, db: DB):
    return ProfileService(db).add_weight(ctx, dto)


@router.patch("/body-weight/{id}", response_model=BodyWeightDTO)
def update_weight_route(id: RecordId, patch: BodyWeightPatchDTO, ctx: WriteUser, db: DB):
    return ProfileService(db).update_weight(ctx, id, patch)
