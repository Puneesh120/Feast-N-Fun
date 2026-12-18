from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.exceptions import ValidationError
from django.utils import timezone

from orders.models import Order
from orders.services import OrderService
from reviews.models import Review
from cart.services import CartService
from cart.views import get_current_cart


def _build_live_navigation_state(order):
    """
    Computes live delivery captain bike navigation phase, ETA, distance, and route progress
    for the Swiggy/Zomato style tracking map.
    """
    assignment = getattr(order, 'delivery_assignment', None)
    partner = assignment.partner if assignment else None
    partner_name = ""
    partner_vehicle = "Scooter"
    partner_rating = "4.9"
    if partner:
        partner_name = partner.get_full_name() or partner.username
        profile = getattr(partner, 'delivery_profile', None)
        if profile:
            partner_vehicle = profile.get_vehicle_type_display()
            partner_rating = str(profile.rating)

    now = timezone.now()

    if order.status in (Order.Status.CANCELLED, Order.Status.REJECTED):
        return {
            'nav_phase': 'TERMINATED',
            'nav_headline': f"Order {order.get_status_display()}",
            'nav_instruction': order.cancellation_reason or order.rejection_reason or "Delivery cancelled",
            'eta_minutes': 0,
            'distance_km': 0.0,
            'route_progress': 0.0,
            'has_partner': bool(partner),
            'partner_name': partner_name,
            'partner_vehicle': partner_vehicle,
            'partner_rating': partner_rating,
            'assignment_status': assignment.status if assignment else 'NONE',
        }

    if order.status == Order.Status.DELIVERED:
        return {
            'nav_phase': 'DELIVERED',
            'nav_headline': f"Delivered to {order.recipient_name}",
            'nav_instruction': f"Captain {partner_name or 'Feast N Fun'} has arrived at {order.delivery_street}",
            'eta_minutes': 0,
            'distance_km': 0.0,
            'route_progress': 1.0,
            'has_partner': bool(partner),
            'partner_name': partner_name,
            'partner_vehicle': partner_vehicle,
            'partner_rating': partner_rating,
            'assignment_status': assignment.status if assignment else 'DELIVERED',
        }

    if order.status in (Order.Status.PICKED_UP, Order.Status.OUT_FOR_DELIVERY):
        elapsed = (now - assignment.picked_up_at).total_seconds() if (assignment and assignment.picked_up_at) else 15
        # Smooth progress along restaurant -> customer leg (loops slowly at end until marked delivered)
        progress = min(0.92, max(0.12, 0.12 + (elapsed / 180.0) * 0.80))
        distance_km = round(max(0.2, 3.2 * (1.0 - progress)), 1)
        eta_min = max(1, int(round(12 * (1.0 - progress))))
        return {
            'nav_phase': 'CAPTAIN_TO_CUSTOMER',
            'nav_headline': f"Captain {partner_name or 'Courier'} is riding towards you!",
            'nav_instruction': f"Picked up from {order.restaurant.name} → Approaching {order.delivery_street}",
            'eta_minutes': eta_min,
            'distance_km': distance_km,
            'route_progress': round(progress, 3),
            'has_partner': bool(partner),
            'partner_name': partner_name,
            'partner_vehicle': partner_vehicle,
            'partner_rating': partner_rating,
            'assignment_status': assignment.status if assignment else 'EN_ROUTE',
        }

    if partner and assignment and assignment.status in ('ACCEPTED', 'ARRIVED_AT_KITCHEN'):
        if assignment.status == 'ARRIVED_AT_KITCHEN':
            progress = 0.96
            distance_km = 0.1
            eta_min = 1
        else:
            elapsed = (now - assignment.claimed_at).total_seconds() if assignment.claimed_at else 10
            progress = min(0.92, max(0.15, 0.15 + (elapsed / 120.0) * 0.77))
            distance_km = round(max(0.1, 1.6 * (1.0 - progress)), 1)
            eta_min = max(1, int(round(5 * (1.0 - progress))))

        return {
            'nav_phase': 'CAPTAIN_TO_RESTAURANT',
            'nav_headline': f"Captain {partner_name} is riding towards {order.restaurant.name}",
            'nav_instruction': f"Heading to kitchen at {order.restaurant.street_address} to collect your order",
            'eta_minutes': eta_min,
            'distance_km': distance_km,
            'route_progress': round(progress, 3),
            'has_partner': True,
            'partner_name': partner_name,
            'partner_vehicle': partner_vehicle,
            'partner_rating': partner_rating,
            'assignment_status': assignment.status,
        }

    # Unassigned / Kitchen Preparing / Searching for Captain
    if order.status == Order.Status.PLACED:
        headline = f"Waiting for {order.restaurant.name} to confirm"
        instr = "Order received • Alerting nearby delivery captains"
    elif order.status == Order.Status.READY_FOR_PICKUP:
        headline = "Food is packed & ready! Assigning nearest Captain..."
        instr = f"Waiting for captain pickup at {order.restaurant.street_address}"
    else:
        headline = f"Chef is preparing your meal at {order.restaurant.name}"
        instr = "Matching a nearby Feast N Fun captain to ride to the restaurant"

    return {
        'nav_phase': 'SEARCHING_CAPTAIN',
        'nav_headline': headline,
        'nav_instruction': instr,
        'eta_minutes': order.prep_time_minutes or 25,
        'distance_km': 3.2,
        'route_progress': 0.0,
        'has_partner': False,
        'partner_name': '',
        'partner_vehicle': '',
        'partner_rating': '',
        'assignment_status': assignment.status if assignment else 'UNASSIGNED',
    }


@login_required
def order_tracking_view(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related('restaurant', 'payment', 'delivery_assignment__partner')
        .prefetch_related('items__addons', 'status_history'),
        id=order_id
    )

    # Permission check: customer, staff of the restaurant, assigned courier, or admin
    is_customer = (order.customer == request.user)
    is_staff = order.restaurant.staff_members.filter(user=request.user, is_active=True).exists()
    is_courier = hasattr(order, 'delivery_assignment') and order.delivery_assignment.partner == request.user
    is_admin = request.user.is_admin_role()

    if not (is_customer or is_staff or is_courier or is_admin):
        messages.error(request, "You do not have permission to view this order.")
        return redirect('landing')

    # Existing review check
    existing_review = getattr(order, 'review', None)

    # Define stage sequence for step indicator
    stages = [
        ('PLACED', 'Order Placed', 'Order received by Feast N Fun'),
        ('CONFIRMED', 'Confirmed', 'Kitchen accepted order'),
        ('PREPARING', 'In Kitchen', 'Food is being freshly prepared'),
        ('READY_FOR_PICKUP', 'Ready', 'Packed & waiting for courier'),
        ('OUT_FOR_DELIVERY', 'Out for Delivery', 'Courier en route to your door'),
        ('DELIVERED', 'Delivered', 'Delivered & ready to savor'),
    ]

    status_weights = {
        'PLACED': 1,
        'CONFIRMED': 2,
        'PREPARING': 3,
        'READY_FOR_PICKUP': 4,
        'PICKED_UP': 5,
        'OUT_FOR_DELIVERY': 5,
        'DELIVERED': 6,
        'CANCELLED': 0,
        'REJECTED': 0,
    }
    current_weight = status_weights.get(order.status, 1)

    nav_state = _build_live_navigation_state(order)

    context = {
        'order': order,
        'existing_review': existing_review,
        'stages': stages,
        'current_weight': current_weight,
        'can_cancel': order.can_be_cancelled and is_customer,
        'nav_state': nav_state,
    }
    return render(request, 'orders/order_tracking.html', context)


@login_required
def cancel_order_view(request, order_id):
    if request.method != 'POST':
        return redirect('order_tracking', order_id=order_id)

    order = get_object_or_404(Order, id=order_id)
    if order.customer != request.user and not request.user.is_admin_role():
        messages.error(request, "Unauthorized action.")
        return redirect('order_tracking', order_id=order_id)

    reason = request.POST.get('cancellation_reason', 'Cancelled by customer').strip()

    try:
        OrderService.transition_order_status(
            order=order,
            new_status=Order.Status.CANCELLED,
            user=request.user,
            notes=reason
        )
        messages.success(request, f"Order {order.order_number} has been cancelled.")
    except ValidationError as err:
        messages.error(request, str(err))

    return redirect('order_tracking', order_id=order_id)


@login_required
def order_history_view(request):
    orders = Order.objects.filter(customer=request.user).select_related('restaurant', 'payment').order_by('-created_at')
    return render(request, 'orders/order_history.html', {'orders': orders})


@login_required
def order_receipt_view(request, order_id):
    order = get_object_or_404(
        Order.objects.select_related('restaurant', 'payment').prefetch_related('items__addons'),
        id=order_id
    )
    if order.customer != request.user and not request.user.is_admin_role():
        messages.error(request, "You do not have permission to view this receipt.")
        return redirect('landing')
    return render(request, 'orders/order_receipt.html', {'order': order})


@login_required
def reorder_view(request, order_id):
    order = get_object_or_404(Order, id=order_id, customer=request.user)
    cart = get_current_cart(request)

    # Clear any conflicting cart items from other restaurants
    if cart.restaurant and cart.restaurant != order.restaurant:
        cart.items.all().delete()

    cart.restaurant = order.restaurant
    cart.save()

    added_count = 0
    for order_item in order.items.all():
        if order_item.item and order_item.item.is_available:
            CartService.add_to_cart(
                cart=cart,
                item_id=order_item.item.id,
                quantity=order_item.quantity,
                instructions=order_item.special_instructions
            )
            added_count += 1

    if added_count > 0:
        messages.success(request, f"Added items from past order {order.order_number} to your cart.")
    else:
        messages.warning(request, "Dishes from this previous order are currently unavailable.")

    return redirect('cart_view')


def api_order_status(request, order_id):
    """
    Real-time polling endpoint for live order progression & captain navigation telemetry.
    """
    order = get_object_or_404(
        Order.objects.select_related('restaurant', 'payment', 'delivery_assignment__partner'),
        id=order_id
    )
    nav_state = _build_live_navigation_state(order)
    payment = getattr(order, 'payment', None)
    return JsonResponse({
        'order_number': order.order_number,
        'status': order.status,
        'status_display': order.get_status_display(),
        'is_active': order.is_active,
        'estimated_delivery': order.estimated_delivery_time.isoformat() if order.estimated_delivery_time else None,
        'payment_status': payment.status if payment else 'PENDING',
        'payment_method': payment.payment_method if payment else 'COD',
        **nav_state,
    })
