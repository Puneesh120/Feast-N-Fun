from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError

from orders.models import Order
from payments.models import Payment
from payments.services import PaymentService
from notifications.models import Notification


@login_required
def payment_checkout_view(request, order_id):
    """
    Dedicated Payment Gateway screen for online payments (UPI, Card, NetBanking)
    with explicit failure simulation and fallback to Cash on Delivery (COD).
    """
    order = get_object_or_404(
        Order.objects.select_related('restaurant', 'payment'),
        id=order_id
    )

    if order.customer != request.user and not request.user.is_admin_role():
        messages.error(request, "You do not have permission to pay for this order.")
        return redirect('landing')

    payment = getattr(order, 'payment', None)
    if not payment:
        payment = PaymentService.initiate_mock_payment(order)

    if payment.status == Payment.Status.COMPLETED:
        messages.info(request, f"Payment for Order {order.order_number} is already settled.")
        return redirect('order_tracking', order_id=order.id)

    if request.method == 'POST':
        action = request.POST.get('action', 'pay_online').strip()

        if action == 'switch_to_cod':
            try:
                PaymentService.switch_to_cod(payment)
                messages.success(
                    request,
                    f"Switched to Cash on Delivery! Please pay ₹{order.final_total} when your order arrives."
                )
                return redirect('order_tracking', order_id=order.id)
            except ValidationError as err:
                messages.error(request, str(err))

        elif action == 'fail_payment':
            reason = request.POST.get('failure_reason', 'Payment declined by bank / UPI timeout').strip()
            PaymentService.process_mock_payment_failure(payment, failure_reason=reason)
            messages.error(request, f"Payment Failed: {reason}. You can retry online or switch to Cash on Delivery.")

        elif action == 'pay_online':
            online_channel = request.POST.get('online_channel', 'UPI').strip().upper()
            upi_id = request.POST.get('upi_id', '').strip()
            card_number = request.POST.get('card_number', '').replace(' ', '').strip()
            bank_name = request.POST.get('bank_name', 'HDFC Bank').strip()

            if online_channel == 'UPI':
                if not upi_id or '@' not in upi_id:
                    messages.error(request, "Please enter a valid UPI ID (e.g. name@okaxis) or select a UPI app.")
                    return render(request, 'payments/payment_checkout.html', {'order': order, 'payment': payment})
                payment.payment_method = Payment.Method.UPI
                payment.save(update_fields=['payment_method', 'updated_at'])
                PaymentService.process_mock_payment_success(payment, mock_card_last4="UPI", channel=f"UPI:{upi_id}")

            elif online_channel == 'CARD':
                digits = ''.join(ch for ch in card_number if ch.isdigit())
                if len(digits) < 12:
                    messages.error(request, "Please enter at least 12 digits for the test card number.")
                    return render(request, 'payments/payment_checkout.html', {'order': order, 'payment': payment})
                payment.payment_method = Payment.Method.CARD
                payment.save(update_fields=['payment_method', 'updated_at'])
                PaymentService.process_mock_payment_success(payment, mock_card_last4=digits[-4:], channel="CARD")

            else:
                payment.payment_method = Payment.Method.MOCK_GATEWAY
                payment.save(update_fields=['payment_method', 'updated_at'])
                PaymentService.process_mock_payment_success(payment, mock_card_last4="NB", channel=f"NETBANKING:{bank_name}")

            Notification.objects.create(
                recipient=order.customer,
                title="Payment Settled",
                message=f"Online payment of ₹{order.final_total} succeeded for Order {order.order_number}.",
                notification_type=Notification.NotificationType.ORDER_UPDATE,
                related_order=order,
                link_url=f"/orders/{order.id}/track/"
            )

            messages.success(
                request,
                f"Payment of ₹{order.final_total} received! Order {order.order_number} is confirmed."
            )
            return redirect('order_tracking', order_id=order.id)

    return render(request, 'payments/payment_checkout.html', {
        'order': order,
        'payment': payment,
    })
