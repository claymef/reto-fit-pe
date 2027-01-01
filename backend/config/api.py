from ninja import NinjaAPI
from ninja.errors import HttpError, ValidationError
from ninja_jwt.authentication import JWTAuth

from accounts.api import auth_router, profile_router
from assistant.api import router as assistant_router
from arena.api import router as arena_router
from core.errors import http_error_handler, validation_error_handler
from dashboard.api import router as dashboard_router
from nutrition.api import router as nutrition_router
from progress.api import router as progress_router
from training.api import router as training_router

api = NinjaAPI(
    title="RetoFit PE",
    version="1",
    auth=JWTAuth(),
)
api.add_router("/auth/", auth_router)
api.add_router("/profiles/", profile_router)
api.add_router("/nutrition/", nutrition_router)
# Keep the original routes as aliases for already deployed clients.
api.add_router("/", nutrition_router, url_name_prefix="nutrition_legacy")
api.add_router("/", training_router)
api.add_router("/dashboard/", dashboard_router)
api.add_router("/", progress_router)
api.add_router("/assistant/", assistant_router)
api.add_router("/arena/", arena_router)
api.add_exception_handler(HttpError, http_error_handler)
api.add_exception_handler(ValidationError, validation_error_handler)


@api.get("/health", auth=None)
def health(request):
    return {"status": "ok"}
