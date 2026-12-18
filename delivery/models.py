from decimal import Decimal
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel
from accounts.models import User
from orders.models import Order


class DeliveryAssignment(TimeStampedModel):
    class Status(models.TextChoices):
        UNASSIGNED = 'UNASSIGNED', 'Waiting for Courier'
        ACCEPTED = 'ACCEPTED', 'Courier Assigned & Heading to Kitchen'
        ARRIVED_AT_KITCHEN = 'ARRIVED_AT_KITCHEN', 'Arrived at Kitchen'
        PICKED_UP = 'PICKED_UP', 'Order Picked Up'
        EN_ROUTE = 'EN_ROUTE', 'Out for Delivery to Customer'
        DELIVERED = 'DELIVERED', 'Delivered to Customer'
        CANCELLED = 'CANCELLED', 'Assignment Cancelled'

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='delivery_assignment')
    partner = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='deliveries_handled'
    )
    status = models.CharField(max_length=25, choices=Status.choices, default=Status.UNASSIGNED, db_index=True)
    
    # Financial payout for courier
    partner_fee = models.DecimalField(max_digits=6, decimal_places=2, default=35.00)

    # Lifecycle Timestamps
    claimed_at = models.DateTimeField(null=True, blank=True)
    arrived_at_kitchen_at = models.DateTimeField(null=True, blank=True)
    picked_up_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    # Verification / Dropoff notes
    proof_of_delivery_image = models.ImageField(upload_to='proof_of_delivery/', blank=True, null=True)
    delivery_notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def accept_by_partner(self, partner_user):
        self.partner = partner_user
        self.status = self.Status.ACCEPTED
        self.claimed_at = timezone.now()
        self.save(update_fields=['partner', 'status', 'claimed_at', 'updated_at'])

    def mark_arrived_at_kitchen(self):
        self.status = self.Status.ARRIVED_AT_KITCHEN
        self.arrived_at_kitchen_at = timezone.now()
        self.save(update_fields=['status', 'arrived_at_kitchen_at', 'updated_at'])

    def confirm_pickup(self):
        self.status = self.Status.PICKED_UP
        self.picked_up_at = timezone.now()
        self.save(update_fields=['status', 'picked_up_at', 'updated_at'])
        # Also sync order state
        self.order.transition_to(Order.Status.PICKED_UP, user=self.partner, notes="Courier confirmed food pickup")
        self.order.transition_to(Order.Status.OUT_FOR_DELIVERY, user=self.partner, notes="Courier en route to customer")

    def confirm_delivered(self, notes=""):
        self.status = self.Status.DELIVERED
        self.delivered_at = timezone.now()
        self.delivery_notes = notes
        self.save(update_fields=['status', 'delivered_at', 'delivery_notes', 'updated_at'])
        # Settle Cash on Delivery payment upon successful doorstep collection
        if hasattr(self.order, 'payment') and self.order.payment.payment_method == 'COD' and self.order.payment.status == 'PENDING':
            self.order.payment.mark_completed(gateway_id="COD_COLLECTED_AT_DOOR")
        # Also sync order state
        self.order.transition_to(Order.Status.DELIVERED, user=self.partner, notes=notes or "Courier confirmed delivery")

    def __str__(self):
        partner_name = self.partner.username if self.partner else "Unassigned"
        return f"Delivery for {self.order.order_number}: {self.get_status_display()} ({partner_name})"


class DeliveryLocationUpdate(TimeStampedModel):
    assignment = models.ForeignKey(DeliveryAssignment, on_delete=models.CASCADE, related_name='location_trail')
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    recorded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-recorded_at']

    def __str__(self):
        return f"Loc {self.assignment.order.order_number} @ ({self.latitude}, {self.longitude})"
