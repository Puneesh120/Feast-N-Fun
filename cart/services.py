from decimal import Decimal
from django.db import transaction
from cart.models import Cart, CartItem, CartItemAddOn
from menu.models import MenuItem, MenuVariant, AddOn
from promotions.models import Coupon, CouponRedemption
from orders.models import Order


class CartService:
    @staticmethod
    def get_or_create_cart(user=None, session_key=None):
        """
        Retrieves or creates an active cart for an authenticated user or anonymous session.
        If user signs in, any session cart is merged or adopted.
        """
        if user and user.is_authenticated:
            cart = Cart.objects.filter(user=user).first()
            if not cart:
                # If there's an existing session cart, associate it with this user
                if session_key:
                    cart = Cart.objects.filter(session_key=session_key, user__isnull=True).first()
                    if cart:
                        cart.user = user
                        cart.save()
            if not cart:
                cart = Cart.objects.create(user=user)
            return cart
        elif session_key:
            cart, _ = Cart.objects.get_or_create(session_key=session_key, user__isnull=True)
            return cart
        return None

    @classmethod
    @transaction.atomic
    def add_to_cart(cls, cart, item_id, quantity=1, variant_id=None, addon_ids=None, instructions=""):
        """
        Adds an item to the cart, enforcing single-restaurant policy.
        Returns (success: bool, cart_item, error_message: str)
        """
        try:
            quantity = max(1, min(20, int(quantity)))
        except (TypeError, ValueError):
            quantity = 1

        item = MenuItem.objects.select_related('restaurant').filter(id=item_id, is_available=True).first()
        if not item:
            return False, None, "Selected menu item is unavailable."

        # Enforce single restaurant policy
        if cart.restaurant and cart.items.exists() and cart.restaurant != item.restaurant:
            return False, None, f"Your cart already contains items from '{cart.restaurant.name}'. Please clear your cart to order from '{item.restaurant.name}'."

        if not cart.restaurant:
            cart.restaurant = item.restaurant
            cart.save(update_fields=['restaurant', 'updated_at'])

        # Validate variant belongs to this item
        variant = None
        if variant_id:
            variant = MenuVariant.objects.filter(id=variant_id, item=item).first()

        # Normalize add-ons belonging to this item
        valid_addons = []
        valid_addon_ids = set()
        if addon_ids:
            valid_addons = list(AddOn.objects.filter(id__in=addon_ids, group__item=item, is_available=True))
            valid_addon_ids = {a.id for a in valid_addons}

        # Check if identical item configuration already exists in cart
        for existing_item in cart.items.filter(item=item, variant=variant):
            existing_addon_ids = set(existing_item.selected_addons.values_list('addon_id', flat=True))
            if existing_addon_ids == valid_addon_ids:
                existing_item.quantity = min(20, existing_item.quantity + quantity)
                if instructions:
                    existing_item.special_instructions = instructions
                existing_item.save()
                return True, existing_item, ""

        cart_item = CartItem.objects.create(
            cart=cart,
            item=item,
            variant=variant,
            quantity=quantity,
            special_instructions=instructions or ""
        )

        for addon in valid_addons:
            CartItemAddOn.objects.create(cart_item=cart_item, addon=addon)

        cart.save(update_fields=['updated_at'])
        return True, cart_item, ""

    @classmethod
    def validate_coupon_for_cart(cls, coupon, cart, user=None):
        """
        Validates coupon window, restaurant exclusivity, first-order flag, per-user cap, and min order.
        Returns (is_valid: bool, discount: Decimal, error_message: str)
        """
        if not coupon:
            return False, Decimal('0.00'), "Coupon code is invalid."

        is_valid, reason = coupon.is_currently_valid()
        if not is_valid:
            return False, Decimal('0.00'), reason

        if coupon.restaurant and cart.restaurant and coupon.restaurant_id != cart.restaurant_id:
            return False, Decimal('0.00'), f"Coupon '{coupon.code}' is valid only for {coupon.restaurant.name}."

        effective_user = user or cart.user
        if effective_user and effective_user.is_authenticated:
            if coupon.is_first_order_only:
                has_prior_order = Order.objects.filter(customer=effective_user).exclude(
                    status__in=[Order.Status.CANCELLED, Order.Status.REJECTED]
                ).exists()
                if has_prior_order:
                    return False, Decimal('0.00'), f"Coupon '{coupon.code}' is valid only on your first order."

            user_redemptions = CouponRedemption.objects.filter(coupon=coupon, user=effective_user).count()
            if user_redemptions >= coupon.max_uses_per_customer:
                return False, Decimal('0.00'), f"You have already reached the usage limit for coupon '{coupon.code}'."

        disc, min_err = coupon.calculate_discount(cart.subtotal)
        if min_err:
            return False, Decimal('0.00'), min_err

        return True, disc, ""

    @classmethod
    def calculate_totals(cls, cart):
        """
        Computes accurate financial breakdown for checkout.
        """
        subtotal = cart.subtotal
        packaging = cart.packaging_charge
        delivery = cart.delivery_fee
        tax = cart.estimated_tax
        delivery_tip = Decimal(str(cart.delivery_tip or '0.00')).quantize(Decimal('0.01'))
        if cart.total_items == 0:
            delivery_tip = Decimal('0.00')
        discount = Decimal('0.00')
        coupon_obj = None

        if cart.applied_coupon_code:
            coupon = Coupon.objects.filter(code__iexact=cart.applied_coupon_code).first()
            if coupon:
                ok, disc, _ = cls.validate_coupon_for_cart(coupon, cart, user=cart.user)
                if ok:
                    discount = disc
                    coupon_obj = coupon

        final_total = max(Decimal('0.00'), subtotal + packaging + delivery + tax + delivery_tip - discount)

        return {
            'subtotal': subtotal,
            'packaging_charge': packaging,
            'delivery_fee': delivery,
            'tax_amount': tax,
            'delivery_tip': delivery_tip,
            'discount_amount': discount,
            'final_total': final_total.quantize(Decimal('0.01')),
            'coupon': coupon_obj,
        }
