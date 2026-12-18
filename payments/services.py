import hashlib
import hmac
import uuid
from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from django.conf import settings
from django.utils import timezone

from payments.models import Payment, PaymentEvent, Refund
from orders.models import Order


class PaymentService:
    @classmethod
    def initiate_mock_payment(cls, order):
        """
        Creates or retrieves pending payment record for an order.
        """
        payment, created = Payment.objects.get_or_create(
            order=order,
            defaults={
                'payment_method': Payment.Method.MOCK_GATEWAY,
                'status': Payment.Status.PENDING,
                'amount': order.final_total,
            }
        )
        return payment

    @classmethod
    @transaction.atomic
    def process_mock_payment_success(cls, payment, mock_card_last4="4242", channel="ONLINE", instrument_detail=""):
        """
        Processes simulated online payment settlement with idempotency verification.
        """
        if payment.status == Payment.Status.COMPLETED:
            return payment  # Idempotent return

        if instrument_detail:
            payment.instrument_detail = instrument_detail
            payment.save(update_fields=['instrument_detail', 'updated_at'])

        mock_gateway_id = f"mock_pay_{uuid.uuid4().hex[:12]}"
        mock_signature = hmac.new(
            key=settings.SECRET_KEY.encode('utf-8'),
            msg=f"{payment.transaction_reference}:{payment.amount}".encode('utf-8'),
            digestmod=hashlib.sha256
        ).hexdigest()

        payment.mark_completed(gateway_id=mock_gateway_id, signature=mock_signature)

        PaymentEvent.objects.create(
            payment=payment,
            event_type="PAYMENT_AUTHORIZED_AND_CAPTURED",
            raw_payload=f'{{"gateway_id": "{mock_gateway_id}", "channel": "{channel}", "instrument": "{instrument_detail}", "card_last4": "{mock_card_last4}", "amount": "{payment.amount}"}}'
        )

        return payment

    @classmethod
    @transaction.atomic
    def switch_to_cod(cls, payment):
        """
        Converts an unsettled online payment into Cash on Delivery.
        """
        if payment.status == Payment.Status.COMPLETED:
            raise ValidationError("Completed payments cannot be switched to Cash on Delivery.")

        payment.payment_method = Payment.Method.COD
        payment.status = Payment.Status.PENDING
        payment.error_message = ""
        payment.save(update_fields=['payment_method', 'status', 'error_message', 'updated_at'])

        PaymentEvent.objects.create(
            payment=payment,
            event_type="SWITCHED_TO_COD",
            raw_payload=f'{{"amount": "{payment.amount}"}}'
        )

        return payment

    @classmethod
    @transaction.atomic
    def process_mock_payment_failure(cls, payment, failure_reason="Card was declined by issuing bank"):
        payment.mark_failed(error=failure_reason)
        PaymentEvent.objects.create(
            payment=payment,
            event_type="PAYMENT_DECLINED",
            raw_payload=f'{{"reason": "{failure_reason}"}}'
        )
        return payment

    @classmethod
    @transaction.atomic
    def process_refund(cls, payment, amount=None, reason="Order cancelled"):
        if payment.status != Payment.Status.COMPLETED:
            raise ValidationError("Cannot refund an unsettled payment.")

        refund_amount = amount or payment.amount
        if refund_amount > payment.amount:
            raise ValidationError("Refund amount cannot exceed paid amount.")

        refund = Refund.objects.create(
            payment=payment,
            amount=refund_amount,
            reason=reason,
            status=Refund.Status.PROCESSED,
            processed_at=timezone.now()
        )

        payment.status = Payment.Status.REFUNDED
        payment.save(update_fields=['status', 'updated_at'])

        PaymentEvent.objects.create(
            payment=payment,
            event_type="PAYMENT_REFUNDED",
            raw_payload=f'{{"refund_ref": "{refund.refund_reference}", "amount": "{refund_amount}", "reason": "{reason}"}}'
        )

        return refund
