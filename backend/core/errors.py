from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import JsonResponse
from ninja.errors import HttpError, ValidationError as NinjaValidationError


def validation_error_handler(request, exc):
    if isinstance(exc, (DjangoValidationError, NinjaValidationError)):
        return JsonResponse(
            {
                "error": {
                    "code": "datos_invalidos",
                    "message": "Revisa los datos ingresados e inténtalo nuevamente.",
                }
            },
            status=400,
        )
    raise exc


def http_error_handler(request, exc):
    messages = {
        401: "Inicia sesión para continuar.",
        403: "No tienes permiso para realizar esta acción.",
        404: "No se encontró el recurso solicitado.",
    }
    return JsonResponse(
        {
            "error": {
                "code": {
                    401: "autenticacion_requerida",
                    403: "permiso_denegado",
                    404: "recurso_no_encontrado",
                }.get(exc.status_code, "solicitud_invalida"),
                "message": messages.get(
                    exc.status_code, "No se pudo completar la solicitud."
                ),
            }
        },
        status=exc.status_code,
    )
