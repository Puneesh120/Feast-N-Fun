from decimal import Decimal
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel
from accounts.models import User
from restaurants.models import Restaurant


class Coupon(TimeStampedModel):
    class DiscountType(models.TextChoices):
        PERCENTAGE = 'PERCENTAGE', 'Percentage Discount (%)'
        FIXED = 'FIXED', 'Fixed Amount (₹)'

    code = models.CharField(max_length=30, unique=True, db_index=True)
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    discount_type = models.CharField(max_length=15, choices=DiscountType.choices, default=DiscountType.PERCENTAGE)
    discount_value = models.DecimalField(max_digits=6, decimal_places=2, help_text="Percentage (e.g. 20) or Rupee amount (e.g. 100.00)")
    
    # Eligibility & Limits
    min_order_amount = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)
    max_discount_cap = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True, help_text="Cap limit for percentage coupons")
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, null=True, blank=True, related_name='exclusive_coupons', help_text="Leave blank for platform-wide coupon")
    
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField()
    max_uses = models.PositiveIntegerField(default=1000)
    current_uses = models.PositiveIntegerField(default=0)
    max_uses_per_customer = models.PositiveIntegerField(default=1)
    is_first_order_only = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']

    def is_currently_valid(self):
        now = timezone.now()
        if not self.is_active:
            return False, "This coupon is currently inactive."
        if now < self.valid_from:
            return False, "This coupon is not active yet."
        if now > self.valid_until:
            return False, "This coupon has expired."
        if self.current_uses >= self.max_uses:
            return False, "This coupon has reached its maximum total usage limit."
        return True, ""

    def calculate_discount(self, subtotal):
        if subtotal < self.min_order_amount:
            return Decimal('0.00'), f"Minimum order amount of ₹{self.min_order_amount} required."
        
        if self.discount_type == self.DiscountType.PERCENTAGE:
            calc = (subtotal * (self.discount_value / Decimal('100.00'))).quantize(Decimal('0.01'))
            if self.max_discount_cap and calc > self.max_discount_cap:
                calc = self.max_discount_cap
        else:
            calc = min(self.discount_value, subtotal).quantize(Decimal('0.01'))

        return calc, ""

    def __str__(self):
        return f"{self.code} ({self.get_discount_type_display()} - {self.discount_value})"


class CouponRedemption(TimeStampedModel):
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='redemptions')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='coupon_redemptions')
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='coupon_redemptions', null=True, blank=True)
    discount_applied = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} redeemed {self.coupon.code} for -${self.discount_applied}"
