from decimal import Decimal
from django.db import transaction
from cart.models import Cart, CartItem, CartItemAddOn
from menu.models import MenuItem, MenuVariant, AddOn
from promotions.models import Coupon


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
        item = MenuItem.objects.select_related('restaurant').filter(id=item_id, is_available=True).first()
        if not item:
            return False, None, "Selected menu item is unavailable."

        # Enforce single restaurant policy
        if cart.restaurant and cart.items.exists() and cart.restaurant != item.restaurant:
            return False, None, f"Your cart already contains items from '{cart.restaurant.name}'. Please clear your cart to order from '{item.restaurant.name}'."

        if not cart.restaurant:
            cart.restaurant = item.restaurant
            cart.save(update_fields=['restaurant', 'updated_at'])

        # Validate variant
        variant = None
        if variant_id:
            variant = MenuVariant.objects.filter(id=variant_id, item=item).first()

        # Check if identical item configuration already exists in cart
        existing_item = cart.items.filter(item=item, variant=variant).first()
        if existing_item:
            existing_addon_ids = set(existing_item.selected_addons.values_list('addon_id', flat=True))
            incoming_addon_ids = set(addon_ids or [])
            if existing_addon_ids == incoming_addon_ids:
                existing_item.quantity += quantity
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

        if addon_ids:
            addons = AddOn.objects.filter(id__in=addon_ids, is_available=True)
            for addon in addons:
                CartItemAddOn.objects.create(cart_item=cart_item, addon=addon)

        cart.save(update_fields=['updated_at'])
        return True, cart_item, ""

    @classmethod
    def calculate_totals(cls, cart):
        """
        Computes accurate financial breakdown for checkout.
        """
        subtotal = cart.subtotal
        packaging = cart.packaging_charge
        delivery = cart.delivery_fee
        tax = cart.estimated_tax
        discount = Decimal('0.00')
        coupon_obj = None

        if cart.applied_coupon_code:
            coupon = Coupon.objects.filter(code__iexact=cart.applied_coupon_code).first()
            if coupon:
                is_valid, _ = coupon.is_currently_valid()
                if is_valid:
                    disc, _ = coupon.calculate_discount(subtotal)
                    discount = disc
                    coupon_obj = coupon

        final_total = max(Decimal('0.00'), subtotal + packaging + delivery + tax - discount)

        return {
            'subtotal': subtotal,
            'packaging_charge': packaging,
            'delivery_fee': delivery,
            'tax_amount': tax,
            'discount_amount': discount,
            'final_total': final_total.quantize(Decimal('0.01')),
            'coupon': coupon_obj,
        }
