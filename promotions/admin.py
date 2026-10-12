from django.contrib import admin
from promotions.models import Coupon, CouponRedemption


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_type', 'discount_value', 'min_order_amount', 'current_uses', 'max_uses', 'is_active')
    list_filter = ('discount_type', 'is_active')
    search_fields = ('code', 'title')


@admin.register(CouponRedemption)
class CouponRedemptionAdmin(admin.ModelAdmin):
    list_display = ('coupon', 'user', 'order', 'discount_applied', 'created_at')
