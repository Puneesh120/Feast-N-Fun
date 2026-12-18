from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.core.exceptions import ValidationError

from orders.models import Order
from orders.services import OrderService
from reviews.models import Review
from cart.services import CartService
from cart.views import get_current_cart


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

    context = {
        'order': order,
        'existing_review': existing_review,
        'stages': stages,
        'current_weight': current_weight,
        'can_cancel': order.can_be_cancelled and is_customer,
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
    Real-time polling endpoint for live order progression.
    """
    order = get_object_or_404(Order, id=order_id)
    return JsonResponse({
        'order_number': order.order_number,
        'status': order.status,
        'status_display': order.get_status_display(),
        'is_active': order.is_active,
        'estimated_delivery': order.estimated_delivery_time.isoformat() if order.estimated_delivery_time else None,
    })
