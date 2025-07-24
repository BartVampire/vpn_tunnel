import uvicorn
from admin import views
from api import router as main_router
from core import db_helper
from core import log as logger
from core import settings
from create_fastapi_app import create_app
from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from sqladmin import Admin
from starlette.responses import JSONResponse
from services.monitoring import monitoring_service

main_app = create_app(
    create_custom_static_urls=True  # Создание статических роутеров документации (Swagger)
)
# Настройка Sentry
monitoring_service.setup_sentry(service_name="vpn-backend")

# Настройка Prometheus
instrumentator = monitoring_service.setup_prometheus(app_name="vpn_backend")
instrumentator.instrument(app=main_app).expose(
    app=main_app, endpoint=settings.api.prefix + settings.metrics.endpoint
)  # Добавляет /metrics эндпоинт

main_app.exception_handler(RequestValidationError)

main_app.include_router(main_router)
admin = Admin(
    app=main_app,
    engine=db_helper.engine,
    base_url=settings.api.prefix + "/project_d_admin",
    title="Административная панель",
)
for admin_view in views:
    admin.add_view(admin_view)

print(f"Роутеры: {main_app.routes}")


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
):  # pylint: disable=unused-argument
    """Обработчик исключения валидации запроса"""
    logger.error(f"🛑 Ошибка валидации запроса: {exc}")
    # Можно вернуть стандартный ответ
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": jsonable_encoder(exc.errors())},
    )


if __name__ == "__main__":
    uvicorn.run(
        "main:main_app", reload=True, host=settings.run.host, port=settings.run.port
    )  # Запуск приложения на сервере
