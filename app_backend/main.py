import uvicorn
from fastapi import Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from api import router as main_router
from core import log as logger
from core import settings
from create_fastapi_app import create_app

main_app = create_app(
    create_custom_static_urls=True  # Создание статических роутеров документации (Swagger)
)

main_app.exception_handler(RequestValidationError)

main_app.include_router(main_router)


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
