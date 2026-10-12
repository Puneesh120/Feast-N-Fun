from django.contrib import admin
from payments.models import Payment, PaymentEvent, Refund


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_reference', 'order', 'payment_method', 'status', 'amount', 'paid_at')
    list_filter = ('payment_method', 'status', 'paid_at')


@admin.register(Refund)
class RefundAdmin(admin.ModelAdmin):
    list_display = ('refund_reference', 'payment', 'amount', 'status', 'processed_at')
