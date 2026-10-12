from django.db import models
from core.models import TimeStampedModel
from accounts.models import User
from orders.models import Order


class Notification(TimeStampedModel):
    class NotificationType(models.TextChoices):
        ORDER_UPDATE = 'ORDER_UPDATE', 'Order Status Update'
        DELIVERY_ALERT = 'DELIVERY_ALERT', 'Delivery Notification'
        PROMO = 'PROMO', 'Special Offer'
        SYSTEM = 'SYSTEM', 'Platform Announcement'

    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=150)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        default=NotificationType.ORDER_UPDATE
    )
    related_order = models.ForeignKey(Order, on_delete=models.CASCADE, null=True, blank=True, related_name='notifications')
    is_read = models.BooleanField(default=False, db_index=True)
    link_url = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-created_at']

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.save(update_fields=['is_read', 'updated_at'])

    def __str__(self):
        return f"[{self.get_notification_type_display()}] {self.title} -> {self.recipient.username}"
