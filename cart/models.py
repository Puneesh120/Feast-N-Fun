from decimal import Decimal
from django.conf import settings
from django.db import models
from core.models import TimeStampedModel
from accounts.models import User
from restaurants.models import Restaurant
from menu.models import MenuItem, MenuVariant, AddOn


class Cart(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='carts', null=True, blank=True)
    session_key = models.CharField(max_length=64, blank=True, null=True, db_index=True)
    restaurant = models.ForeignKey(Restaurant, on_delete=models.SET_NULL, null=True, blank=True, related_name='active_carts')
    applied_coupon_code = models.CharField(max_length=50, blank=True)
    delivery_tip = models.DecimalField(max_digits=8, decimal_places=2, default=0.00)

    class Meta:
        ordering = ['-updated_at']

    @property
    def total_items(self):
        return sum(item.quantity for item in self.items.all())

    @property
    def subtotal(self):
        total = Decimal('0.00')
        for item in self.items.all():
            total += item.line_total
        return total.quantize(Decimal('0.01'))

    @property
    def packaging_charge(self):
        if not self.restaurant or self.total_items == 0:
            return Decimal('0.00')
        return Decimal(str(self.restaurant.packaging_fee))

    @property
    def delivery_fee(self):
        if not self.restaurant or self.total_items == 0:
            return Decimal('0.00')
        free_threshold = Decimal(str(getattr(settings, 'SAVORLY_FREE_DELIVERY_THRESHOLD', '499.00')))
        if self.subtotal >= free_threshold:
            return Decimal('0.00')
        return Decimal(str(self.restaurant.base_delivery_fee))

    @property
    def estimated_tax(self):
        if self.subtotal == 0:
            return Decimal('0.00')
        # 5% food tax
        return (self.subtotal * Decimal('0.05')).quantize(Decimal('0.01'))

    def __str__(self):
        owner = self.user.username if self.user else f"Guest ({self.session_key[:8]})"
        return f"Cart: {owner} - {self.total_items} items"


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='cart_entries')
    variant = models.ForeignKey(MenuVariant, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    special_instructions = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['created_at']

    @property
    def unit_price(self):
        base = self.item.base_price
        if self.variant:
            base += self.variant.price_modifier
        addon_total = sum(addon_rel.addon.price for addon_rel in self.selected_addons.all())
        return (base + addon_total).quantize(Decimal('0.01'))

    @property
    def line_total(self):
        return (self.unit_price * self.quantity).quantize(Decimal('0.01'))

    def __str__(self):
        return f"{self.quantity}x {self.item.name} (₹{self.line_total})"


class CartItemAddOn(TimeStampedModel):
    cart_item = models.ForeignKey(CartItem, on_delete=models.CASCADE, related_name='selected_addons')
    addon = models.ForeignKey(AddOn, on_delete=models.CASCADE)

    class Meta:
        unique_together = ('cart_item', 'addon')

    def __str__(self):
        return f"{self.cart_item.item.name} + {self.addon.name}"
