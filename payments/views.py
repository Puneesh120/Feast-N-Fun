from urllib.parse import quote
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError

from orders.models import Order
from payments.models import Payment, PaymentEvent
from payments.services import PaymentService
from payments.qr_utils import generate_qr_svg
from notifications.models import Notification


def _build_upi_qr_context(order, payment):
    upi_vpa = "feastnfun@okicici"
    upi_uri = (
        f"upi://pay?pa={upi_vpa}"
        f"&pn={quote('Feast N Fun')}"
        f"&am={order.final_total:.2f}"
        f"&cu=INR"
        f"&tr={quote(payment.transaction_reference)}"
    )
    upi_qr_svg = generate_qr_svg(upi_uri)
    return {
        'upi_vpa': upi_vpa,
        'upi_uri': upi_uri,
        'upi_qr_svg': upi_qr_svg,
    }


@login_required
def payment_checkout_view(request, order_id):
    """
    Dedicated Payment Gateway screen for online payments (UPI QR Scan & Pay, Card, NetBanking)
    with explicit two-step UPI QR verification, failure simulation, and fallback to Cash on Delivery (COD).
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

    step = request.GET.get('step', 'select').strip()
    upi_mode = request.GET.get('upi_mode', 'QR').strip()
    customer_upi_id = request.GET.get('upi_id', '').strip()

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
            step = 'select'

        elif action == 'start_upi_scan':
            # Show the scannable UPI QR code & wait for confirmation WITHOUT updating status to COMPLETED!
            upi_mode = request.POST.get('upi_mode', 'QR').strip()
            customer_upi_id = request.POST.get('upi_id', '').strip()

            if upi_mode == 'VPA' and (not customer_upi_id or '@' not in customer_upi_id):
                messages.error(request, "Please enter a valid UPI ID (e.g. yourname@okaxis) or use QR Scan & Pay.")
                qr_ctx = _build_upi_qr_context(order, payment)
                return render(request, 'payments/payment_checkout.html', {
                    'order': order,
                    'payment': payment,
                    'step': 'select',
                    'upi_mode': upi_mode,
                    'customer_upi_id': customer_upi_id,
                    **qr_ctx,
                })

            payment.payment_method = Payment.Method.UPI
            payment.status = Payment.Status.PENDING
            payment.error_message = ""
            payment.save(update_fields=['payment_method', 'status', 'error_message', 'updated_at'])

            PaymentEvent.objects.create(
                payment=payment,
                event_type="UPI_QR_INITIATED",
                raw_payload=f'{{"mode": "{upi_mode}", "customer_upi": "{customer_upi_id}", "amount": "{order.final_total}"}}'
            )

            redirect_url = f"{reverse('payment_checkout', kwargs={'order_id': order.id})}?step=upi_scan&upi_mode={quote(upi_mode)}"
            if customer_upi_id:
                redirect_url += f"&upi_id={quote(customer_upi_id)}"
            return redirect(redirect_url)

        elif action == 'confirm_upi_payment':
            # Only after user sees/scans the QR code and confirms payment do we mark COMPLETED
            upi_utr = request.POST.get('upi_utr', '').strip()
            customer_upi_id = request.POST.get('upi_id', '').strip()
            payment.payment_method = Payment.Method.UPI
            payment.save(update_fields=['payment_method', 'updated_at'])

            channel_desc = f"UPI_QR:{upi_utr or 'SCANNED'}"
            if customer_upi_id:
                channel_desc = f"UPI:{customer_upi_id}:{upi_utr or 'APPROVED'}"

            PaymentService.process_mock_payment_success(
                payment,
                mock_card_last4=(upi_utr[-4:] if len(upi_utr) >= 4 else "UPI"),
                channel=channel_desc,
            )

            Notification.objects.create(
                recipient=order.customer,
                title="UPI Payment Settled",
                message=f"UPI payment of ₹{order.final_total} succeeded for Order {order.order_number}.",
                notification_type=Notification.NotificationType.ORDER_UPDATE,
                related_order=order,
                link_url=f"/orders/{order.id}/track/"
            )

            messages.success(
                request,
                f"UPI payment of ₹{order.final_total} verified! Order {order.order_number} is confirmed."
            )
            return redirect('order_tracking', order_id=order.id)

        elif action == 'pay_online':
            online_channel = request.POST.get('online_channel', 'CARD').strip().upper()
            card_number = request.POST.get('card_number', '').replace(' ', '').strip()
            bank_name = request.POST.get('bank_name', 'HDFC Bank').strip()

            if online_channel == 'UPI':
                # Enforce showing QR / Scan & Pay step rather than silent auto-complete
                return redirect(f"{reverse('payment_checkout', kwargs={'order_id': order.id})}?step=upi_scan&upi_mode=QR")

            elif online_channel == 'CARD':
                digits = ''.join(ch for ch in card_number if ch.isdigit())
                if len(digits) < 12:
                    messages.error(request, "Please enter at least 12 digits for the test card number.")
                    qr_ctx = _build_upi_qr_context(order, payment)
                    return render(request, 'payments/payment_checkout.html', {
                        'order': order,
                        'payment': payment,
                        'step': 'select',
                        **qr_ctx,
                    })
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

    qr_ctx = _build_upi_qr_context(order, payment)
    return render(request, 'payments/payment_checkout.html', {
        'order': order,
        'payment': payment,
        'step': step,
        'upi_mode': upi_mode,
        'customer_upi_id': customer_upi_id,
        **qr_ctx,
    })
