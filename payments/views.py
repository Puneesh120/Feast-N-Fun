import uuid
from decimal import Decimal
from urllib.parse import quote
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.http import JsonResponse
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError

from accounts.models import SavedAddress
from cart.services import CartService
from cart.views import get_current_cart
from orders.models import Order
from orders.services import OrderService
from payments.models import Payment, PaymentEvent
from payments.services import PaymentService
from payments.qr_utils import generate_qr_svg
from notifications.models import Notification


COD_MAX_LIMIT = Decimal('5000.00')
DEMO_OTP = "123456"


def _detect_card_network(digits: str) -> str:
    if digits.startswith('4'):
        return 'Visa'
    if digits.startswith(('51', '52', '53', '54', '55')) or (digits[:4].isdigit() and 2221 <= int(digits[:4]) <= 2720):
        return 'Mastercard'
    if digits.startswith(('60', '65', '81', '82', '508')):
        return 'RuPay'
    if digits.startswith(('34', '37')):
        return 'Amex'
    return 'Card'


def _build_upi_qr_context(amount, ref_code):
    upi_vpa = "feastnfun@okicici"
    upi_uri = (
        f"upi://pay?pa={upi_vpa}"
        f"&pn={quote('Feast N Fun')}"
        f"&am={amount:.2f}"
        f"&cu=INR"
        f"&tr={quote(ref_code)}"
    )
    upi_qr_svg = generate_qr_svg(upi_uri)
    return {
        'upi_vpa': upi_vpa,
        'upi_uri': upi_uri,
        'upi_qr_svg': upi_qr_svg,
    }


def _finalize_cart_order(request, cart, address_obj, customer_notes, payment_method, channel, last4="4242", instrument_detail=""):
    order = OrderService.create_order_from_cart(
        cart=cart,
        customer=request.user,
        address_obj=address_obj,
        payment_method=payment_method,
        customer_notes=customer_notes,
    )
    if payment_method == Payment.Method.COD:
        order.payment.instrument_detail = instrument_detail or "Pay Cash to Delivery Captain at Doorstep"
        order.payment.save(update_fields=['instrument_detail', 'updated_at'])
    else:
        PaymentService.process_mock_payment_success(
            order.payment,
            mock_card_last4=last4,
            channel=channel,
            instrument_detail=instrument_detail,
        )
        Notification.objects.create(
            recipient=order.customer,
            title="Payment Confirmed",
            message=f"Payment of ₹{order.final_total} via {instrument_detail or order.payment.get_payment_method_display()} succeeded for Order {order.order_number}.",
            notification_type=Notification.NotificationType.ORDER_UPDATE,
            related_order=order,
            link_url=f"/orders/{order.id}/track/",
        )
    request.session.pop('pending_checkout', None)
    request.session.pop('pending_payment_draft', None)
    return order


@login_required
def checkout_payment_sheet_view(request):
    """
    Swiggy / Zomato style Unified Payment Sheet (/checkout/payment/).
    Preserves the customer's cart and keeps the kitchen queue clean until
    payment is verified (UPI QR / UPI Collect / Card 3DS OTP / Wallet / NetBanking / Pay Later)
    or Cash on Delivery is confirmed.
    """
    cart = get_current_cart(request)
    if not cart or not cart.items.exists():
        messages.warning(request, "Your cart is empty. Please add items before checking out.")
        return redirect('restaurant_list')

    pending_checkout = request.session.get('pending_checkout')
    if not pending_checkout or not pending_checkout.get('address_id'):
        messages.info(request, "Please select a delivery address first.")
        return redirect('checkout')

    address_obj = SavedAddress.objects.filter(
        id=pending_checkout['address_id'],
        user=request.user
    ).first()
    if not address_obj:
        messages.info(request, "Please select a valid delivery address.")
        return redirect('checkout')

    customer_notes = pending_checkout.get('customer_notes', '')
    totals = CartService.calculate_totals(cart)
    cod_eligible = totals['final_total'] <= COD_MAX_LIMIT

    draft = request.session.get('pending_payment_draft') or {}
    if not draft.get('temp_ref'):
        draft['temp_ref'] = f"FNF-{uuid.uuid4().hex[:10].upper()}"
        request.session['pending_payment_draft'] = draft

    step = request.GET.get('step', 'methods').strip()
    failure_banner = ""

    if request.method == 'POST':
        action = request.POST.get('action', '').strip()

        # --- 1. UPI QR Scan & Pay ---
        if action == 'start_upi_qr':
            upi_app = request.POST.get('upi_app', 'Any UPI App').strip()
            draft.update({'mode': 'upi_qr', 'upi_app': upi_app})
            request.session['pending_payment_draft'] = draft
            return redirect(f"{reverse('checkout_payment')}?step=upi_qr")

        elif action == 'confirm_upi_qr':
            upi_utr = request.POST.get('upi_utr', '').strip()
            upi_app = draft.get('upi_app', 'UPI QR')
            instrument = f"UPI QR ({upi_app})" + (f" • UTR {upi_utr}" if upi_utr else "")
            try:
                order = _finalize_cart_order(
                    request, cart, address_obj, customer_notes,
                    Payment.Method.UPI, f"UPI_QR:{upi_app}",
                    last4=(upi_utr[-4:] if len(upi_utr) >= 4 else "QR"),
                    instrument_detail=instrument,
                )
                messages.success(request, f"UPI payment of ₹{order.final_total} verified! Order {order.order_number} placed.")
                return redirect('order_tracking', order_id=order.id)
            except ValidationError as err:
                messages.error(request, str(err))
                return redirect('cart_view')

        # --- 2. UPI ID / Collect Request ---
        elif action == 'start_upi_collect':
            upi_id = request.POST.get('upi_id', '').strip()
            if not upi_id or '@' not in upi_id or len(upi_id.split('@')[0]) < 2 or len(upi_id.split('@')[1]) < 2:
                messages.error(request, "Enter a valid UPI ID (e.g. yourname@okicici, mobile@ybl, user@paytm).")
                step = 'methods'
            else:
                draft.update({'mode': 'upi_collect', 'upi_id': upi_id})
                request.session['pending_payment_draft'] = draft
                return redirect(f"{reverse('checkout_payment')}?step=upi_collect")

        elif action == 'confirm_upi_collect':
            upi_id = draft.get('upi_id') or request.POST.get('upi_id', '').strip()
            if not upi_id or '@' not in upi_id:
                messages.error(request, "Missing UPI ID. Please try again.")
                return redirect('checkout_payment')
            try:
                order = _finalize_cart_order(
                    request, cart, address_obj, customer_notes,
                    Payment.Method.UPI, f"UPI_COLLECT:{upi_id}",
                    last4="UPI",
                    instrument_detail=f"UPI • {upi_id}",
                )
                messages.success(request, f"UPI request approved for ₹{order.final_total}! Order {order.order_number} placed.")
                return redirect('order_tracking', order_id=order.id)
            except ValidationError as err:
                messages.error(request, str(err))
                return redirect('cart_view')

        # --- 3. Credit / Debit Card + 3DS OTP ---
        elif action == 'start_card_otp':
            raw_num = request.POST.get('card_number', '')
            digits = ''.join(ch for ch in raw_num if ch.isdigit())
            expiry = request.POST.get('card_expiry', '').strip()
            cvv = request.POST.get('card_cvv', '').strip()
            holder = request.POST.get('card_holder', '').strip() or (request.user.get_full_name() or request.user.username)

            if len(digits) < 13 or len(digits) > 19:
                messages.error(request, "Please enter a valid 13–19 digit Credit or Debit card number.")
            elif '/' not in expiry or len(expiry) < 4:
                messages.error(request, "Please enter a valid expiry date (MM/YY).")
            elif not cvv.isdigit() or len(cvv) not in (3, 4):
                messages.error(request, "Please enter a valid 3 or 4 digit CVV.")
            else:
                network = _detect_card_network(digits)
                last4 = digits[-4:]
                draft.update({'mode': 'card_otp', 'network': network, 'last4': last4, 'holder': holder})
                request.session['pending_payment_draft'] = draft
                return redirect(f"{reverse('checkout_payment')}?step=card_otp")

        elif action == 'confirm_card_otp':
            otp = request.POST.get('otp_code', '').strip()
            if otp != DEMO_OTP:
                messages.error(request, f"Invalid 3D Secure OTP. Please enter demo OTP {DEMO_OTP}.")
                step = 'card_otp'
            else:
                network = draft.get('network', 'Card')
                last4 = draft.get('last4', '4242')
                try:
                    order = _finalize_cart_order(
                        request, cart, address_obj, customer_notes,
                        Payment.Method.CARD, f"CARD_{network.upper()}",
                        last4=last4,
                        instrument_detail=f"{network} •••• {last4}",
                    )
                    messages.success(request, f"Card payment of ₹{order.final_total} verified! Order {order.order_number} placed.")
                    return redirect('order_tracking', order_id=order.id)
                except ValidationError as err:
                    messages.error(request, str(err))
                    return redirect('cart_view')

        # --- 4. Wallets (Amazon Pay / Paytm / PhonePe / Mobikwik) ---
        elif action == 'start_wallet_otp':
            wallet_provider = request.POST.get('wallet_provider', 'Amazon Pay').strip()
            wallet_phone = request.POST.get('wallet_phone', '').strip()
            digits = ''.join(ch for ch in wallet_phone if ch.isdigit())
            if len(digits) < 10:
                messages.error(request, "Please enter a valid 10-digit mobile number linked to your wallet.")
            else:
                draft.update({'mode': 'wallet_otp', 'wallet_provider': wallet_provider, 'wallet_phone': digits[-10:]})
                request.session['pending_payment_draft'] = draft
                return redirect(f"{reverse('checkout_payment')}?step=wallet_otp")

        elif action == 'confirm_wallet_otp':
            otp = request.POST.get('otp_code', '').strip()
            if otp != DEMO_OTP:
                messages.error(request, f"Invalid wallet OTP. Please enter demo OTP {DEMO_OTP}.")
                step = 'wallet_otp'
            else:
                provider = draft.get('wallet_provider', 'Digital Wallet')
                phone = draft.get('wallet_phone', '')
                try:
                    order = _finalize_cart_order(
                        request, cart, address_obj, customer_notes,
                        Payment.Method.WALLET, f"WALLET:{provider}",
                        last4=(phone[-4:] if phone else "WALL"),
                        instrument_detail=f"{provider} ({phone})" if phone else provider,
                    )
                    messages.success(request, f"Paid ₹{order.final_total} via {provider}! Order {order.order_number} placed.")
                    return redirect('order_tracking', order_id=order.id)
                except ValidationError as err:
                    messages.error(request, str(err))
                    return redirect('cart_view')

        # --- 5. NetBanking ---
        elif action == 'start_netbanking':
            bank_name = request.POST.get('bank_name', 'HDFC Bank').strip()
            draft.update({'mode': 'netbanking_auth', 'bank_name': bank_name})
            request.session['pending_payment_draft'] = draft
            return redirect(f"{reverse('checkout_payment')}?step=netbanking_auth")

        elif action == 'confirm_netbanking':
            bank_name = draft.get('bank_name', 'HDFC Bank')
            try:
                order = _finalize_cart_order(
                    request, cart, address_obj, customer_notes,
                    Payment.Method.NETBANKING, f"NB:{bank_name}",
                    last4="NB",
                    instrument_detail=f"{bank_name} NetBanking",
                )
                messages.success(request, f"NetBanking payment of ₹{order.final_total} completed! Order {order.order_number} placed.")
                return redirect('order_tracking', order_id=order.id)
            except ValidationError as err:
                messages.error(request, str(err))
                return redirect('cart_view')

        # --- 6. Pay Later (Simpl / LazyPay) ---
        elif action == 'confirm_pay_later':
            provider = request.POST.get('paylater_provider', 'Simpl Pay Later').strip()
            try:
                order = _finalize_cart_order(
                    request, cart, address_obj, customer_notes,
                    Payment.Method.PAY_LATER, f"PAY_LATER:{provider}",
                    last4="LATER",
                    instrument_detail=f"{provider}",
                )
                messages.success(request, f"Order {order.order_number} confirmed with {provider}!")
                return redirect('order_tracking', order_id=order.id)
            except ValidationError as err:
                messages.error(request, str(err))
                return redirect('cart_view')

        # --- 7. Cash on Delivery (COD) ---
        elif action == 'confirm_cod':
            if not cod_eligible:
                messages.error(request, f"Cash on Delivery is unavailable for orders above ₹{COD_MAX_LIMIT}.")
            else:
                try:
                    order = _finalize_cart_order(
                        request, cart, address_obj, customer_notes,
                        Payment.Method.COD, "COD",
                        instrument_detail="Pay Cash to Delivery Captain at Doorstep",
                    )
                    messages.success(request, f"Order {order.order_number} confirmed with Cash on Delivery! Pay ₹{order.final_total} at delivery.")
                    return redirect('order_tracking', order_id=order.id)
                except ValidationError as err:
                    messages.error(request, str(err))
                    return redirect('cart_view')

        # --- 8. Simulate Payment Failure (keeps cart intact!) ---
        elif action == 'simulate_failure':
            reason = request.POST.get('failure_reason', 'Bank declined transaction / UPI verification timed out').strip()
            failure_banner = f"{reason}. Your cart items are safe—retry any payment method or switch to Cash on Delivery."
            step = 'methods'

    qr_ctx = _build_upi_qr_context(totals['final_total'], draft['temp_ref'])
    return render(request, 'payments/payment_sheet.html', {
        'cart': cart,
        'totals': totals,
        'address': address_obj,
        'step': step,
        'draft': draft,
        'cod_eligible': cod_eligible,
        'cod_max_limit': COD_MAX_LIMIT,
        'demo_otp': DEMO_OTP,
        'failure_banner': failure_banner,
        **qr_ctx,
    })


@login_required
def payment_checkout_view(request, order_id):
    """
    Order-bound Payment Screen (/orders/<order_id>/pay/) for completing or retrying
    payment on an existing pending/failed order, or switching it to Cash on Delivery.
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
            if order.final_total > COD_MAX_LIMIT:
                messages.error(request, f"Cash on Delivery is unavailable for orders above ₹{COD_MAX_LIMIT}.")
            else:
                try:
                    PaymentService.switch_to_cod(payment)
                    payment.instrument_detail = "Pay Cash to Delivery Captain at Doorstep"
                    payment.save(update_fields=['instrument_detail', 'updated_at'])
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
            upi_mode = request.POST.get('upi_mode', 'QR').strip()
            customer_upi_id = request.POST.get('upi_id', '').strip()

            if upi_mode == 'VPA' and (not customer_upi_id or '@' not in customer_upi_id):
                messages.error(request, "Please enter a valid UPI ID (e.g. yourname@okaxis) or use QR Scan & Pay.")
                qr_ctx = _build_upi_qr_context(order.final_total, payment.transaction_reference)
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
            upi_utr = request.POST.get('upi_utr', '').strip()
            customer_upi_id = request.POST.get('upi_id', '').strip()
            payment.payment_method = Payment.Method.UPI
            payment.save(update_fields=['payment_method', 'updated_at'])

            instrument = f"UPI • {customer_upi_id}" if customer_upi_id else "UPI QR Scan"
            if upi_utr:
                instrument += f" (UTR {upi_utr})"

            PaymentService.process_mock_payment_success(
                payment,
                mock_card_last4=(upi_utr[-4:] if len(upi_utr) >= 4 else "UPI"),
                channel="UPI_QR" if not customer_upi_id else f"UPI:{customer_upi_id}",
                instrument_detail=instrument,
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
                return redirect(f"{reverse('payment_checkout', kwargs={'order_id': order.id})}?step=upi_scan&upi_mode=QR")
            elif online_channel == 'CARD':
                digits = ''.join(ch for ch in card_number if ch.isdigit())
                if len(digits) < 12:
                    messages.error(request, "Please enter at least 12 digits for the test card number.")
                    qr_ctx = _build_upi_qr_context(order.final_total, payment.transaction_reference)
                    return render(request, 'payments/payment_checkout.html', {
                        'order': order,
                        'payment': payment,
                        'step': 'select',
                        **qr_ctx,
                    })
                net = _detect_card_network(digits)
                payment.payment_method = Payment.Method.CARD
                payment.save(update_fields=['payment_method', 'updated_at'])
                PaymentService.process_mock_payment_success(
                    payment,
                    mock_card_last4=digits[-4:],
                    channel="CARD",
                    instrument_detail=f"{net} •••• {digits[-4:]}",
                )
            else:
                payment.payment_method = Payment.Method.NETBANKING
                payment.save(update_fields=['payment_method', 'updated_at'])
                PaymentService.process_mock_payment_success(
                    payment,
                    mock_card_last4="NB",
                    channel=f"NETBANKING:{bank_name}",
                    instrument_detail=f"{bank_name} NetBanking",
                )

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

    qr_ctx = _build_upi_qr_context(order.final_total, payment.transaction_reference)
    return render(request, 'payments/payment_checkout.html', {
        'order': order,
        'payment': payment,
        'step': step,
        'upi_mode': upi_mode,
        'customer_upi_id': customer_upi_id,
        **qr_ctx,
    })


@login_required
def checkout_payment_auto_verify_view(request):
    """
    Automatic gateway callback / polling endpoint for UPI QR & UPI Collect on /checkout/payment/.
    Automatically settles the payment to COMPLETED, creates the order, and returns the tracking URL.
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    cart = get_current_cart(request)
    pending_checkout = request.session.get('pending_checkout')
    draft = request.session.get('pending_payment_draft') or {}

    if not cart or not cart.items.exists() or not pending_checkout:
        return JsonResponse({'success': False, 'error': 'No active checkout session'}, status=400)

    address_obj = SavedAddress.objects.filter(
        id=pending_checkout.get('address_id'),
        user=request.user
    ).first()
    if not address_obj:
        return JsonResponse({'success': False, 'error': 'Invalid delivery address'}, status=400)

    mode = draft.get('mode', 'upi_qr')
    auto_utr = f"4352{uuid.uuid4().hex[:8].upper()}"

    if mode == 'upi_collect':
        upi_id = draft.get('upi_id', 'verified@upi')
        instrument = f"UPI • {upi_id} (Auto-Verified)"
        channel = f"UPI_COLLECT:{upi_id}"
    else:
        upi_app = draft.get('upi_app', 'UPI QR')
        instrument = f"UPI QR ({upi_app}) • UTR {auto_utr}"
        channel = f"UPI_QR:{upi_app}"

    try:
        order = _finalize_cart_order(
            request,
            cart,
            address_obj,
            pending_checkout.get('customer_notes', ''),
            Payment.Method.UPI,
            channel,
            last4=auto_utr[-4:],
            instrument_detail=instrument,
        )
        return JsonResponse({
            'success': True,
            'status': order.payment.status,
            'order_number': order.order_number,
            'redirect_url': reverse('order_tracking', kwargs={'order_id': order.id}),
        })
    except ValidationError as err:
        return JsonResponse({'success': False, 'error': str(err)}, status=400)


@login_required
def order_payment_auto_verify_view(request, order_id):
    """
    Automatic gateway callback / polling endpoint for existing unpaid orders (/orders/<id>/pay/).
    Automatically changes payment status to COMPLETED and returns tracking redirect URL.
    """
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)

    order = get_object_or_404(Order.objects.select_related('payment'), id=order_id)
    if order.customer != request.user and not request.user.is_admin_role():
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=403)

    payment = getattr(order, 'payment', None) or PaymentService.initiate_mock_payment(order)
    if payment.status == Payment.Status.COMPLETED:
        return JsonResponse({
            'success': True,
            'status': payment.status,
            'redirect_url': reverse('order_tracking', kwargs={'order_id': order.id}),
        })

    auto_utr = f"4352{uuid.uuid4().hex[:8].upper()}"
    upi_id = request.POST.get('upi_id', '').strip()
    instrument = f"UPI • {upi_id} (Auto-Verified)" if upi_id else f"UPI QR • UTR {auto_utr}"

    payment.payment_method = Payment.Method.UPI
    payment.save(update_fields=['payment_method', 'updated_at'])

    PaymentService.process_mock_payment_success(
        payment,
        mock_card_last4=auto_utr[-4:],
        channel="UPI_AUTO_VERIFIED",
        instrument_detail=instrument,
    )

    Notification.objects.create(
        recipient=order.customer,
        title="UPI Payment Settled",
        message=f"UPI payment of ₹{order.final_total} verified for Order {order.order_number}.",
        notification_type=Notification.NotificationType.ORDER_UPDATE,
        related_order=order,
        link_url=f"/orders/{order.id}/track/",
    )

    return JsonResponse({
        'success': True,
        'status': payment.status,
        'redirect_url': reverse('order_tracking', kwargs={'order_id': order.id}),
    })
