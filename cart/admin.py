from django.contrib import admin
from cart.models import Cart, CartItem, CartItemAddOn


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'session_key', 'restaurant', 'applied_coupon_code', 'updated_at')
    inlines = [CartItemInline]
