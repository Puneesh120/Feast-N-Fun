from django.shortcuts import redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from orders.models import Order
from reviews.models import Review


@login_required
def submit_review_view(request, order_id):
    if request.method != 'POST':
        return redirect('order_tracking', order_id=order_id)

    order = get_object_or_404(Order, id=order_id, customer=request.user)

    if order.status != Order.Status.DELIVERED:
        messages.error(request, "Reviews can only be submitted for completed deliveries.")
        return redirect('order_tracking', order_id=order_id)

    if hasattr(order, 'review'):
        messages.warning(request, "You have already reviewed this order.")
        return redirect('order_tracking', order_id=order_id)

    rating = int(request.POST.get('rating', 5))
    title = request.POST.get('title', '').strip()
    comment = request.POST.get('comment', '').strip()

    Review.objects.create(
        customer=request.user,
        restaurant=order.restaurant,
        order=order,
        rating=rating,
        title=title,
        comment=comment,
        moderation_status=Review.ModerationStatus.APPROVED
    )

    messages.success(request, "Thank you! Your verified dining review has been posted.")
    return redirect('order_tracking', order_id=order_id)
