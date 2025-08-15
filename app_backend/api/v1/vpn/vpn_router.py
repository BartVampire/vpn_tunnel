from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core import db_helper
from models.user.user_orm import UserORM
from models.server.server_orm import ServerORM
from models.key.key_orm import KeyORM
from schemas.key_schemas import KeyResponseSchema
from services.remnawave.remnawave_integration import VPNIntegrationService

router = APIRouter(prefix="/api/v1/vpn", tags=["VPN Management"])


@router.post(
    "/keys/create",
    summary="🔑 Создать VPN ключ для пользователя",
    response_model=KeyResponseSchema,
    status_code=status.HTTP_201_CREATED,
)
async def create_vpn_key(
    telegram_id: int,
    server_name: Optional[str] = None,
    expiry_days: int = 30,
    tariff_id: Optional[int] = None,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Создать новый VPN ключ для пользователя.

    Если server_name не указан, выбирается оптимальный сервер автоматически.
    """
    try:
        # Получаем пользователя
        user_orm = UserORM(session=db)
        user = await user_orm.get_by_telegram_id(telegram_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден"
            )

        # Получаем или выбираем сервер
        server_orm = ServerORM(session=db)

        if server_name:
            server = await server_orm.get_server_by_name(server_name)
            if not server:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Сервер {server_name} не найден",
                )
        else:
            # Выбираем оптимальный сервер
            from schemas.server_schemas import ServerSelectionSchema

            selection = ServerSelectionSchema.model_validate(
                {
                    "user_level": 0,
                    "require_premium": tariff_id is not None,
                    "max_load": 85,
                }
            )

            server = await server_orm.get_optimal_server(selection)
            if not server:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Нет доступных серверов",
                )

        # Создаем VPN ключ
        vpn_service = VPNIntegrationService(db)
        key = await vpn_service.create_vpn_key(
            user=user, server=server, expiry_days=expiry_days, tariff_id=tariff_id
        )

        await db.commit()

        return KeyResponseSchema.model_validate(key)

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.post("/keys/{key_id}/renew", summary="🔄 Продлить VPN ключ")
async def renew_vpn_key(
    key_id: int,
    additional_days: int = 30,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Продлить существующий VPN ключ"""
    try:
        # Получаем ключ
        key_orm = KeyORM(session=db)
        key = await key_orm.get_by_id(key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Ключ не найден"
            )

        # Продлеваем через интеграцию
        vpn_service = VPNIntegrationService(db)
        success = await vpn_service.extend_key(key, additional_days)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Не удалось продлить ключ",
            )

        await db.commit()

        return {"message": f"Ключ продлен на {additional_days} дней"}

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.post("/keys/{key_id}/disable", summary="🚫 Отключить VPN ключ")
async def disable_vpn_key(
    key_id: int, db: AsyncSession = Depends(db_helper.session_getter)
):
    """Отключить VPN ключ"""
    try:
        key_orm = KeyORM(session=db)
        key = await key_orm.get_by_id(key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Ключ не найден"
            )

        vpn_service = VPNIntegrationService(db)
        success = await vpn_service.disable_key(key)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Не удалось отключить ключ",
            )

        await db.commit()

        return {"message": "Ключ отключен"}

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.delete("/keys/{key_id}", summary="🗑️ Удалить VPN ключ")
async def delete_vpn_key(
    key_id: int, db: AsyncSession = Depends(db_helper.session_getter)
):
    """Полностью удалить VPN ключ"""
    try:
        key_orm = KeyORM(session=db)
        key = await key_orm.get_by_id(key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Ключ не найден"
            )

        vpn_service = VPNIntegrationService(db)
        success = await vpn_service.delete_key(key)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Не удалось удалить ключ",
            )

        await db.commit()

        return {"message": "Ключ удален"}

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.get("/keys/{key_id}/traffic", summary="📊 Получить статистику трафика")
async def get_key_traffic(
    key_id: int,
    sync: bool = False,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """
    Получить статистику трафика для ключа.

    Если sync=True, сначала синхронизирует данные с VPN сервером.
    """
    try:
        key_orm = KeyORM(session=db)
        key = await key_orm.get_by_id(key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Ключ не найден"
            )

        if sync:
            vpn_service = VPNIntegrationService(db)
            traffic = await vpn_service.sync_traffic_stats(key)
            await db.commit()
        else:
            traffic = {
                "upload": key.total_upload,
                "download": key.total_download,
                "total": key.total_upload + key.total_download,
            }

        return {
            "key_id": key_id,
            "traffic": {
                "upload_bytes": traffic["upload"],
                "download_bytes": traffic["download"],
                "total_bytes": traffic["total"],
                "upload_gb": round(traffic["upload"] / (1024**3), 2),
                "download_gb": round(traffic["download"] / (1024**3), 2),
                "total_gb": round(traffic["total"] / (1024**3), 2),
            },
            "last_sync": datetime.now().isoformat() if sync else key.last_activity,
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.post("/keys/{key_id}/migrate", summary="🚀 Мигрировать ключ на другой сервер")
async def migrate_key(
    key_id: int,
    target_server_name: str,
    db: AsyncSession = Depends(db_helper.session_getter),
):
    """Мигрировать VPN ключ на другой сервер"""
    try:
        # Получаем ключ
        key_orm = KeyORM(session=db)
        key = await key_orm.get_by_id(key_id)
        if not key:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Ключ не найден"
            )

        # Получаем целевой сервер
        server_orm = ServerORM(session=db)
        target_server = await server_orm.get_server_by_name(target_server_name)
        if not target_server:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Сервер {target_server_name} не найден",
            )

        # Проверяем что серверы в одном кластере (опционально)
        if key.server_id == target_server_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ключ уже находится на этом сервере",
            )

        # Выполняем миграцию
        vpn_service = VPNIntegrationService(db)
        new_key = await vpn_service.migrate_key(key, target_server)

        if not new_key:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Не удалось мигрировать ключ",
            )

        await db.commit()

        return {
            "message": "Ключ успешно мигрирован",
            "old_key_id": key_id,
            "new_key_id": new_key.id,
            "new_server": target_server_name,
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )


@router.post(
    "/servers/{server_id}/health-check", summary="🏥 Проверить здоровье сервера"
)
async def check_server_health(
    server_id: int, db: AsyncSession = Depends(db_helper.session_getter)
):
    """Выполнить проверку здоровья VPN сервера"""
    try:
        server_orm = ServerORM(session=db)
        server = await server_orm.get_by_id(server_id)

        vpn_service = VPNIntegrationService(db)
        health_data = await vpn_service.check_server_health(server)

        await db.commit()

        return {
            "server_id": server_id,
            "server_name": server.server_name,
            "health": health_data,
            "checked_at": datetime.now().isoformat(),
        }

    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)
        )
