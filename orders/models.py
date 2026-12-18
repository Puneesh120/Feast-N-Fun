import uuid
from decimal import Decimal
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel
from accounts.models import User, SavedAddress
from restaurants.models import Restaurant
from menu.models import MenuItem


class Order(TimeStampedModel):
    class Status(models.TextChoices):
        PLACED = 'PLACED', 'Order Placed'
        CONFIRMED = 'CONFIRMED', 'Kitchen Confirmed'
        PREPARING = 'PREPARING', 'In the Kitchen'
        READY_FOR_PICKUP = 'READY_FOR_PICKUP', 'Ready for Courier'
        PICKED_UP = 'PICKED_UP', 'Picked Up'
        OUT_FOR_DELIVERY = 'OUT_FOR_DELIVERY', 'Out for Delivery'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'
        REJECTED = 'REJECTED', 'Rejected by Kitchen'

    order_number = models.CharField(max_length=32, unique=True, db_index=True)
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='customer_orders')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.PROTECT, related_name='orders')
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.PLACED, db_index=True)

    # Delivery Address Snapshot
    saved_address = models.ForeignKey(SavedAddress, on_delete=models.SET_NULL, null=True, blank=True)
    recipient_name = models.CharField(max_length=120)
    recipient_phone = models.CharField(max_length=25)
    delivery_street = models.CharField(max_length=255)
    delivery_landmark = models.CharField(max_length=150, blank=True)
    delivery_city = models.CharField(max_length=100)
    delivery_state = models.CharField(max_length=100, default='State')
    delivery_postal_code = models.CharField(max_length=20)
    delivery_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_instructions = models.TextField(blank=True)

    # Financial Breakdown (All Immutable Decimal Snapshots)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2)
    packaging_charge = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    delivery_fee = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    tax_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    discount_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    delivery_tip = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    final_total = models.DecimalField(max_digits=10, decimal_places=2)

    # Handover Security & Coupon info
    delivery_pin = models.CharField(max_length=6, blank=True)
    coupon_code_snapshot = models.CharField(max_length=50, blank=True)

    # Timing
    estimated_delivery_time = models.DateTimeField(null=True, blank=True)
    actual_delivery_time = models.DateTimeField(null=True, blank=True)
    prep_time_minutes = models.PositiveIntegerField(default=25)

    # Notes & Exceptions
    customer_notes = models.TextField(blank=True)
    cancellation_reason = models.TextField(blank=True)
    rejection_reason = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.order_number:
            date_prefix = timezone.now().strftime('%Y%m%d')
            unique_part = uuid.uuid4().hex[:6].upper()
            self.order_number = f"FNF-{date_prefix}-{unique_part}"
        if not self.delivery_pin:
            import secrets
            self.delivery_pin = f"{secrets.randbelow(9000) + 1000}"
        super().save(*args, **kwargs)

    @property
    def is_active(self):
        return self.status not in (self.Status.DELIVERED, self.Status.CANCELLED, self.Status.REJECTED)

    @property
    def can_be_cancelled(self):
        return self.status in (self.Status.PLACED, self.Status.CONFIRMED)

    def transition_to(self, new_status, user=None, notes=""):
        old_status = self.status
        self.status = new_status
        if new_status == self.Status.DELIVERED:
            self.actual_delivery_time = timezone.now()
        self.save(update_fields=['status', 'actual_delivery_time', 'updated_at'])

        OrderStatusHistory.objects.create(
            order=self,
            old_status=old_status,
            new_status=new_status,
            changed_by=user,
            notes=notes
        )

    def __str__(self):
        return f"{self.order_number} - {self.get_status_display()} (₹{self.final_total})"


class OrderItem(TimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(MenuItem, on_delete=models.SET_NULL, null=True, blank=True)
    item_name_snapshot = models.CharField(max_length=150)
    variant_name_snapshot = models.CharField(max_length=80, blank=True)
    unit_price_snapshot = models.DecimalField(max_digits=8, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)
    line_total_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    special_instructions = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return f"{self.quantity}x {self.item_name_snapshot} (₹{self.line_total_snapshot})"


class OrderItemAddOn(TimeStampedModel):
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name='addons')
    addon_name_snapshot = models.CharField(max_length=100)
    price_snapshot = models.DecimalField(max_digits=6, decimal_places=2)

    def __str__(self):
        return f"+ {self.addon_name_snapshot} (₹{self.price_snapshot})"


class OrderStatusHistory(TimeStampedModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history')
    old_status = models.CharField(max_length=25)
    new_status = models.CharField(max_length=25)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.order.order_number}: {self.old_status} -> {self.new_status}"
