from django.contrib import admin
from delivery.models import DeliveryAssignment, DeliveryLocationUpdate


@admin.register(DeliveryAssignment)
class DeliveryAssignmentAdmin(admin.ModelAdmin):
    list_display = ('order', 'partner', 'status', 'partner_fee', 'claimed_at', 'delivered_at')
    list_filter = ('status', 'claimed_at')
