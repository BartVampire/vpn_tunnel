from fastapi import APIRouter

from .auth import auth_routers
from .ban import ban_routers
from .coupon import coupon_routers
from .gift import gift_routers
from .key import key_routers
from .notification import notification_routers
from .payment import payment_routers
from .referral import referral_routers
from .server import server_routers
from .tariff import tariff_routers
from .tracking_source import tracking_source_router
from .user import user_router
from .vpn import vpn_routers

api_router = APIRouter(prefix="/v1")
api_router.include_router(user_router)
api_router.include_router(tracking_source_router)
api_router.include_router(tariff_routers)
api_router.include_router(payment_routers)
api_router.include_router(key_routers)
api_router.include_router(server_routers)
api_router.include_router(coupon_routers)

api_router.include_router(notification_routers)
api_router.include_router(referral_routers)
api_router.include_router(ban_routers)
api_router.include_router(gift_routers)
api_router.include_router(auth_routers)
api_router.include_router(vpn_routers)
