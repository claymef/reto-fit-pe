from ninja_jwt.authentication import JWTAuth
from ninja.errors import HttpError
from ninja.utils import check_csrf


owner_auth = JWTAuth()


class CSRFProtectedCookie:
    def __call__(self, request):
        if check_csrf(request):
            raise HttpError(403, "La verificación de seguridad falló.")
        return True


csrf_protected_cookie = CSRFProtectedCookie()
