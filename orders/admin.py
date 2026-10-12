from django.contrib import admin
from orders.models import Order, OrderItem, OrderItemAddOn, OrderStatusHistory


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ('created_at',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('order_number', 'restaurant', 'customer', 'status', 'final_total', 'created_at')
    list_filter = ('status', 'restaurant', 'created_at')
    search_fields = ('order_number', 'recipient_name', 'customer__username')
    inlines = [OrderItemInline, OrderStatusHistoryInline]
