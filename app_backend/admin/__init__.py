from .views import (BlockedUserAdmin, CouponAdmin, CouponUsageAdmin, GiftAdmin,
                    KeyAdmin, ManualBanAdmin, NotificationAdmin, PaymentAdmin,
                    ReferralAdmin, RefreshTokensAdminView, ServerAdmin,
                    TariffAdmin, TrackingSourceAdmin, UsersAdminView)

views = [
    UsersAdminView,
    TrackingSourceAdmin,
    TariffAdmin,
    ServerAdmin,
    PaymentAdmin,
    KeyAdmin,
    CouponAdmin,
    CouponUsageAdmin,
    ReferralAdmin,
    NotificationAdmin,
    ManualBanAdmin,
    BlockedUserAdmin,
    GiftAdmin,
    RefreshTokensAdminView,
]
