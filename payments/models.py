import uuid
from decimal import Decimal
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel
from orders.models import Order


class Payment(TimeStampedModel):
    class Method(models.TextChoices):
        COD = 'COD', 'Cash on Delivery (COD)'
        UPI = 'UPI', 'UPI (GPay / PhonePe / Paytm / QR)'
        CARD = 'CARD', 'Credit / Debit Card'
        WALLET = 'WALLET', 'Digital Wallet (Amazon Pay / Paytm)'
        NETBANKING = 'NETBANKING', 'NetBanking'
        PAY_LATER = 'PAY_LATER', 'Pay Later (Simpl / LazyPay)'
        MOCK_GATEWAY = 'MOCK_GATEWAY', 'Feast N Fun Online Gateway'

    class Status(models.TextChoices):
        PENDING = 'PENDING', 'Payment Pending'
        COMPLETED = 'COMPLETED', 'Payment Settled'
        FAILED = 'FAILED', 'Payment Failed'
        REFUNDED = 'REFUNDED', 'Payment Refunded'

    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='payment')
    payment_method = models.CharField(max_length=20, choices=Method.choices, default=Method.MOCK_GATEWAY)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=5, default='INR')
    instrument_detail = models.CharField(max_length=120, blank=True, help_text="Masked instrument label e.g. UPI • alice@okicici or Visa •••• 4242")
    
    transaction_reference = models.CharField(max_length=64, unique=True, db_index=True)
    gateway_payment_id = models.CharField(max_length=100, blank=True)
    gateway_signature = models.CharField(max_length=255, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.transaction_reference:
            self.transaction_reference = f"TXN-{uuid.uuid4().hex[:12].upper()}"
        super().save(*args, **kwargs)

    def mark_completed(self, gateway_id="", signature=""):
        self.status = self.Status.COMPLETED
        self.gateway_payment_id = gateway_id
        self.gateway_signature = signature
        self.paid_at = timezone.now()
        self.save(update_fields=['status', 'gateway_payment_id', 'gateway_signature', 'paid_at', 'updated_at'])

    def mark_failed(self, error=""):
        self.status = self.Status.FAILED
        self.error_message = error
        self.save(update_fields=['status', 'error_message', 'updated_at'])

    def __str__(self):
        return f"{self.transaction_reference} - {self.get_payment_method_display()} - ₹{self.amount} ({self.status})"


class PaymentEvent(TimeStampedModel):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='events')
    event_type = models.CharField(max_length=50)
    raw_payload = models.TextField(blank=True)

    def __str__(self):
        return f"{self.payment.transaction_reference}: {self.event_type}"


class Refund(TimeStampedModel):
    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Refund Requested'
        PROCESSED = 'PROCESSED', 'Refund Processed'
        FAILED = 'FAILED', 'Refund Failed'

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name='refunds')
    refund_reference = models.CharField(max_length=64, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)
    processed_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.refund_reference:
            self.refund_reference = f"REF-{uuid.uuid4().hex[:10].upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Refund {self.refund_reference}: ₹{self.amount} ({self.status})"
