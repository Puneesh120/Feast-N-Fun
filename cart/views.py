from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Q

from cart.models import CartItem
from cart.services import CartService
from accounts.models import SavedAddress
from orders.services import OrderService
from payments.models import Payment
from payments.services import PaymentService
from promotions.models import Coupon


def get_current_cart(request):
    if not request.session.session_key:
        request.session.save()
    session_key = request.session.session_key
    user = request.user if request.user.is_authenticated else None
    return CartService.get_or_create_cart(user=user, session_key=session_key)


@login_required
def add_to_cart_view(request):
    if request.method != 'POST':
        return redirect('restaurant_list')

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')
    cart = get_current_cart(request)
    item_id = request.POST.get('item_id')
    try:
        quantity = max(1, min(20, int(request.POST.get('quantity', 1))))
    except (TypeError, ValueError):
        quantity = 1
    variant_id = request.POST.get('variant_id') or None
    addon_ids = request.POST.getlist('addon_ids')
    instructions = request.POST.get('instructions', '').strip()

    success, cart_item, error = CartService.add_to_cart(
        cart=cart,
        item_id=item_id,
        quantity=quantity,
        variant_id=variant_id,
        addon_ids=addon_ids,
        instructions=instructions
    )

    if is_ajax:
        from django.http import JsonResponse
        totals = CartService.calculate_totals(cart)
        return JsonResponse({
            'success': success,
            'error': error,
            'message': f"Added '{cart_item.item.name}' to cart." if success else error,
            'cart_item_id': cart_item.id if cart_item else None,
            'item_id': int(item_id) if item_id else None,
            'item_qty': cart_item.quantity if cart_item else 0,
            'cart_item_count': cart.total_items,
            'cart_subtotal': str(totals['subtotal']),
            'final_total': str(totals['final_total']),
            'sidebar_items': [
                {
                    'id': ci.id,
                    'name': ci.item.name,
                    'variant': ci.variant.name if ci.variant else '',
                    'qty': ci.quantity,
                    'line_total': str(ci.line_total),
                }
                for ci in cart.items.select_related('item', 'variant').all()
            ],
        }, status=200 if success else 400)

    if success:
        messages.success(request, f"Added '{cart_item.item.name}' to your cart.")
    else:
        messages.error(request, error)

    # Return to previous page or cart
    return redirect(request.META.get('HTTP_REFERER', 'cart_view'))


@login_required
def cart_view(request):
    cart = get_current_cart(request)
    totals = CartService.calculate_totals(cart)
    
    # Available coupons applicable for current cart / restaurant
    available_coupons = Coupon.objects.filter(is_active=True)
    if cart.restaurant:
        available_coupons = available_coupons.filter(
            Q(restaurant=cart.restaurant) | Q(restaurant__isnull=True)
        )
    else:
        available_coupons = available_coupons.filter(restaurant__isnull=True)

    context = {
        'cart': cart,
        'totals': totals,
        'available_coupons': available_coupons[:4],
    }
    return render(request, 'cart/cart_view.html', context)


@login_required
def update_cart_item_view(request, item_id):
    if request.method != 'POST':
        return redirect('cart_view')

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')
    cart = get_current_cart(request)
    cart_item = get_object_or_404(CartItem, id=item_id, cart=cart)
    action = request.POST.get('action')
    new_qty = cart_item.quantity
    removed = False

    if action == 'increase':
        cart_item.quantity = min(20, cart_item.quantity + 1)
        cart_item.save()
        new_qty = cart_item.quantity
    elif action == 'decrease':
        if cart_item.quantity > 1:
            cart_item.quantity -= 1
            cart_item.save()
            new_qty = cart_item.quantity
        else:
            cart_item.delete()
            new_qty = 0
            removed = True
    elif action == 'remove':
        cart_item.delete()
        new_qty = 0
        removed = True

    # If cart is now empty, reset restaurant association
    if not cart.items.exists():
        cart.restaurant = None
        cart.applied_coupon_code = ""
        cart.delivery_tip = 0
        cart.save()

    if is_ajax:
        from django.http import JsonResponse
        totals = CartService.calculate_totals(cart)
        return JsonResponse({
            'success': True,
            'cart_item_id': item_id,
            'new_qty': new_qty,
            'removed': removed,
            'cart_item_count': cart.total_items,
            'cart_subtotal': str(totals['subtotal']),
            'final_total': str(totals['final_total']),
            'sidebar_items': [
                {
                    'id': ci.id,
                    'name': ci.item.name,
                    'variant': ci.variant.name if ci.variant else '',
                    'qty': ci.quantity,
                    'line_total': str(ci.line_total),
                }
                for ci in cart.items.select_related('item', 'variant').all()
            ],
        })

    return redirect('cart_view')


@login_required
def set_delivery_tip_view(request):
    if request.method == 'POST':
        from decimal import Decimal, InvalidOperation
        cart = get_current_cart(request)
        raw_tip = request.POST.get('delivery_tip', '0').strip()
        try:
            tip = max(Decimal('0.00'), min(Decimal('500.00'), Decimal(raw_tip)))
        except InvalidOperation:
            tip = Decimal('0.00')
        cart.delivery_tip = tip.quantize(Decimal('0.01'))
        cart.save(update_fields=['delivery_tip', 'updated_at'])
        if tip > 0:
            messages.success(request, f"Thank you! Added ₹{tip} tip for your delivery captain.")
        else:
            messages.info(request, "Delivery captain tip removed.")
    return redirect(request.META.get('HTTP_REFERER') or 'cart_view')


@login_required
def apply_coupon_view(request):
    if request.method != 'POST':
        return redirect('cart_view')

    cart = get_current_cart(request)
    code = request.POST.get('coupon_code', '').strip().upper()

    coupon = Coupon.objects.filter(code=code, is_active=True).first()
    if not coupon:
        messages.error(request, f"Coupon code '{code}' is invalid or expired.")
        return redirect('cart_view')

    ok, disc, reason = CartService.validate_coupon_for_cart(coupon, cart, user=request.user)
    if not ok:
        messages.error(request, reason)
        return redirect('cart_view')

    cart.applied_coupon_code = code
    cart.save(update_fields=['applied_coupon_code', 'updated_at'])
    messages.success(request, f"Coupon '{code}' applied successfully (-₹{disc})!")
    return redirect('cart_view')


@login_required
def remove_coupon_view(request):
    cart = get_current_cart(request)
    cart.applied_coupon_code = ""
    cart.save(update_fields=['applied_coupon_code', 'updated_at'])
    messages.info(request, "Coupon removed from cart.")
    return redirect('cart_view')


@login_required
def clear_cart_view(request):
    cart = get_current_cart(request)
    cart.items.all().delete()
    cart.restaurant = None
    cart.applied_coupon_code = ""
    cart.save()
    messages.info(request, "Your cart has been cleared.")
    return redirect('cart_view')


@login_required
def checkout_view(request):
    cart = get_current_cart(request)
    if not cart or not cart.items.exists():
        messages.warning(request, "Your cart is empty. Please add items before checking out.")
        return redirect('restaurant_list')

    from decimal import Decimal
    totals = CartService.calculate_totals(cart)
    addresses = request.user.saved_addresses.all()
    cod_max_limit = Decimal('5000.00')
    cod_eligible = totals['final_total'] <= cod_max_limit

    if request.method == 'POST':
        address_id = request.POST.get('address_id')
        payment_method = request.POST.get('payment_method', '').strip()
        customer_notes = request.POST.get('customer_notes', '').strip()

        allowed_methods = {
            Payment.Method.COD,
            Payment.Method.MOCK_GATEWAY,
            Payment.Method.UPI,
            Payment.Method.CARD,
            Payment.Method.WALLET,
            Payment.Method.NETBANKING,
            Payment.Method.PAY_LATER,
            'ONLINE',
        }
        if payment_method not in allowed_methods:
            messages.error(request, "Please choose either Online Payment or Cash on Delivery before continuing.")
            return render(request, 'cart/checkout.html', {
                'cart': cart,
                'totals': totals,
                'addresses': addresses,
                'payment_methods': Payment.Method.choices,
                'cod_eligible': cod_eligible,
                'cod_max_limit': cod_max_limit,
            })

        # Handle address selection or on-the-fly creation
        address_obj = None
        if address_id == 'new':
            recipient_name = request.POST.get('recipient_name')
            phone = request.POST.get('phone_number')
            street = request.POST.get('street_address')
            landmark = request.POST.get('landmark', '')
            city = request.POST.get('city', 'Bengaluru')
            postal = request.POST.get('postal_code')
            instructions = request.POST.get('delivery_instructions', '')

            address_obj = SavedAddress.objects.create(
                user=request.user,
                label=SavedAddress.Label.HOME,
                recipient_name=recipient_name,
                phone_number=phone,
                street_address=street,
                landmark=landmark,
                city=city,
                postal_code=postal,
                delivery_instructions=instructions,
                is_default=not addresses.exists()
            )
        else:
            address_obj = get_object_or_404(SavedAddress, id=address_id, user=request.user)

        if payment_method == Payment.Method.COD:
            if not cod_eligible:
                messages.error(
                    request,
                    f"Cash on Delivery is available only for orders up to ₹{cod_max_limit}. Please choose Online Payment."
                )
                return render(request, 'cart/checkout.html', {
                    'cart': cart,
                    'totals': totals,
                    'addresses': addresses,
                    'payment_methods': Payment.Method.choices,
                    'cod_eligible': cod_eligible,
                    'cod_max_limit': cod_max_limit,
                })
            try:
                order = OrderService.create_order_from_cart(
                    cart=cart,
                    customer=request.user,
                    address_obj=address_obj,
                    payment_method=Payment.Method.COD,
                    customer_notes=customer_notes
                )
                order.payment.instrument_detail = "Pay Cash to Delivery Captain at Doorstep"
                order.payment.save(update_fields=['instrument_detail', 'updated_at'])
                messages.success(
                    request,
                    f"Order {order.order_number} confirmed with Cash on Delivery! Pay ₹{order.final_total} when your order arrives."
                )
                return redirect('order_tracking', order_id=order.id)
            except ValidationError as err:
                messages.error(request, str(err))
                return render(request, 'cart/checkout.html', {
                    'cart': cart,
                    'totals': totals,
                    'addresses': addresses,
                    'payment_methods': Payment.Method.choices,
                    'cod_eligible': cod_eligible,
                    'cod_max_limit': cod_max_limit,
                })

        # Cart-safe Online Payment flow: keep cart intact and do NOT notify kitchen until payment is verified!
        request.session['pending_checkout'] = {
            'address_id': address_obj.id,
            'customer_notes': customer_notes,
        }
        request.session.modified = True
        return redirect('checkout_payment')

    context = {
        'cart': cart,
        'totals': totals,
        'addresses': addresses,
        'payment_methods': Payment.Method.choices,
        'cod_eligible': cod_eligible,
        'cod_max_limit': cod_max_limit,
    }
    return render(request, 'cart/checkout.html', context)
