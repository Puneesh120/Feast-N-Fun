import datetime
from decimal import Decimal
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.core.exceptions import ValidationError

from orders.models import Order, OrderItem, OrderItemAddOn, OrderStatusHistory
from cart.services import CartService
from delivery.models import DeliveryAssignment
from payments.models import Payment
from promotions.models import Coupon, CouponRedemption
from notifications.models import Notification


class OrderService:
    @classmethod
    @transaction.atomic
    def create_order_from_cart(cls, cart, customer, address_obj, payment_method, customer_notes=""):
        """
        Converts the user's validated cart into an immutable Order.
        """
        if not cart or not cart.items.exists():
            raise ValidationError("Cannot place order with an empty cart.")

        restaurant = cart.restaurant
        if not restaurant:
            raise ValidationError("Cart is missing an associated restaurant.")

        if not restaurant.is_active or not restaurant.is_accepting_orders:
            raise ValidationError(f"'{restaurant.name}' is currently not accepting orders.")

        # Compute authoritative server totals
        totals = CartService.calculate_totals(cart)
        if totals['subtotal'] < restaurant.minimum_order_amount:
            raise ValidationError(f"Minimum order amount for '{restaurant.name}' is ₹{restaurant.minimum_order_amount}.")

        # Estimated delivery time
        prep_time = max(15, restaurant.estimated_delivery_min)
        estimated_delivery = timezone.now() + datetime.timedelta(minutes=restaurant.estimated_delivery_max)

        # Create Order
        order = Order.objects.create(
            customer=customer,
            restaurant=restaurant,
            status=Order.Status.PLACED,
            saved_address=address_obj,
            recipient_name=address_obj.recipient_name,
            recipient_phone=address_obj.phone_number,
            delivery_street=address_obj.street_address,
            delivery_landmark=address_obj.landmark,
            delivery_city=address_obj.city,
            delivery_state=address_obj.state,
            delivery_postal_code=address_obj.postal_code,
            delivery_latitude=address_obj.latitude,
            delivery_longitude=address_obj.longitude,
            delivery_instructions=address_obj.delivery_instructions,
            subtotal=totals['subtotal'],
            packaging_charge=totals['packaging_charge'],
            delivery_fee=totals['delivery_fee'],
            tax_amount=totals['tax_amount'],
            discount_amount=totals['discount_amount'],
            delivery_tip=totals['delivery_tip'],
            final_total=totals['final_total'],
            coupon_code_snapshot=cart.applied_coupon_code,
            estimated_delivery_time=estimated_delivery,
            prep_time_minutes=prep_time,
            customer_notes=customer_notes,
        )

        # Snapshot order items
        for cart_item in cart.items.all():
            variant_name = cart_item.variant.name if cart_item.variant else ""
            order_item = OrderItem.objects.create(
                order=order,
                item=cart_item.item,
                item_name_snapshot=cart_item.item.name,
                variant_name_snapshot=variant_name,
                unit_price_snapshot=cart_item.unit_price,
                quantity=cart_item.quantity,
                line_total_snapshot=cart_item.line_total,
                special_instructions=cart_item.special_instructions,
            )
            for addon_rel in cart_item.selected_addons.all():
                OrderItemAddOn.objects.create(
                    order_item=order_item,
                    addon_name_snapshot=addon_rel.addon.name,
                    price_snapshot=addon_rel.addon.price,
                )

        # Record coupon redemption with row-level lock to enforce usage limits under concurrency
        if totals['coupon']:
            coupon = Coupon.objects.select_for_update().filter(pk=totals['coupon'].pk).first()
            if not coupon or coupon.current_uses >= coupon.max_uses:
                raise ValidationError("This promotional coupon has just reached its maximum limit.")
            CouponRedemption.objects.create(
                coupon=coupon,
                user=customer,
                order=order,
                discount_applied=totals['discount_amount'],
            )
            Coupon.objects.filter(pk=coupon.pk).update(current_uses=F('current_uses') + 1)

        # Initial Status History
        OrderStatusHistory.objects.create(
            order=order,
            old_status="NONE",
            new_status=Order.Status.PLACED,
            changed_by=customer,
            notes="Order placed by customer"
        )

        # Create Delivery Assignment (waiting for courier; payout in INR + 100% of rider tip)
        DeliveryAssignment.objects.create(
            order=order,
            status=DeliveryAssignment.Status.UNASSIGNED,
            partner_fee=Decimal('35.00') + (totals['delivery_fee'] * Decimal('0.5')) + totals['delivery_tip']
        )

        # Create Payment Record
        initial_pay_status = Payment.Status.PENDING
        payment = Payment.objects.create(
            order=order,
            payment_method=payment_method,
            status=initial_pay_status,
            amount=order.final_total,
        )

        # Create Notification for Customer
        Notification.objects.create(
            recipient=customer,
            title="Order Placed Successfully",
            message=f"Your order {order.order_number} from {restaurant.name} has been placed (Handover PIN: {order.delivery_pin}).",
            notification_type=Notification.NotificationType.ORDER_UPDATE,
            related_order=order,
            link_url=f"/orders/{order.id}/track/"
        )

        # Clear Cart
        cart.items.all().delete()
        cart.applied_coupon_code = ""
        cart.delivery_tip = Decimal('0.00')
        cart.restaurant = None
        cart.save()

        return order

    @classmethod
    @transaction.atomic
    def transition_order_status(cls, order, new_status, user, notes=""):
        """
        Validates authority and transitions an order to a new lifecycle state.
        """
        valid_transitions = {
            Order.Status.PLACED: [Order.Status.CONFIRMED, Order.Status.CANCELLED, Order.Status.REJECTED],
            Order.Status.CONFIRMED: [Order.Status.PREPARING, Order.Status.CANCELLED],
            Order.Status.PREPARING: [Order.Status.READY_FOR_PICKUP, Order.Status.CANCELLED],
            Order.Status.READY_FOR_PICKUP: [Order.Status.PICKED_UP, Order.Status.CANCELLED],
            Order.Status.PICKED_UP: [Order.Status.OUT_FOR_DELIVERY],
            Order.Status.OUT_FOR_DELIVERY: [Order.Status.DELIVERED],
            Order.Status.DELIVERED: [],
            Order.Status.CANCELLED: [],
            Order.Status.REJECTED: [],
        }

        if new_status not in valid_transitions.get(order.status, []):
            raise ValidationError(f"Cannot transition order from '{order.status}' to '{new_status}'.")

        # Role checks
        if new_status in (Order.Status.CONFIRMED, Order.Status.PREPARING, Order.Status.READY_FOR_PICKUP, Order.Status.REJECTED):
            is_staff = order.restaurant.staff_members.filter(user=user, is_active=True).exists()
            if not is_staff and not user.is_admin_role():
                raise ValidationError("Only authorized restaurant staff or administrators can update kitchen status.")

        if new_status in (Order.Status.PICKED_UP, Order.Status.OUT_FOR_DELIVERY, Order.Status.DELIVERED):
            assignment = getattr(order, 'delivery_assignment', None)
            is_driver = (assignment and assignment.partner == user)
            if not is_driver and not user.is_admin_role():
                raise ValidationError("Only the assigned delivery partner or an administrator can update transit status.")

        if new_status == Order.Status.CANCELLED:
            if user == order.customer and not order.can_be_cancelled:
                raise ValidationError("Order cannot be cancelled after the kitchen has started food preparation.")

        order.transition_to(new_status, user=user, notes=notes)

        # Cancel delivery assignment & auto-refund settled online payments when an order is cancelled or rejected
        refund_note = ""
        if new_status in (Order.Status.CANCELLED, Order.Status.REJECTED):
            assignment = getattr(order, 'delivery_assignment', None)
            if assignment and assignment.status != DeliveryAssignment.Status.CANCELLED:
                assignment.status = DeliveryAssignment.Status.CANCELLED
                assignment.save(update_fields=['status', 'updated_at'])
            payment = getattr(order, 'payment', None)
            if payment and payment.status == Payment.Status.COMPLETED:
                from payments.services import PaymentService
                refund = PaymentService.process_refund(
                    payment,
                    reason=notes or f"Order {new_status.lower()}"
                )
                refund_note = f" A refund of ₹{refund.amount} ({refund.refund_reference}) has been initiated."

        # Notify customer
        status_labels = {
            Order.Status.CONFIRMED: "The kitchen has confirmed your order.",
            Order.Status.PREPARING: "Your food is being freshly prepared in the kitchen.",
            Order.Status.READY_FOR_PICKUP: "Your order is packed and ready for courier pickup.",
            Order.Status.PICKED_UP: "Courier has collected your order.",
            Order.Status.OUT_FOR_DELIVERY: "Courier is heading to your delivery address.",
            Order.Status.DELIVERED: "Your order has arrived! Enjoy your meal.",
            Order.Status.CANCELLED: f"Your order has been cancelled: {notes}.{refund_note}",
            Order.Status.REJECTED: f"The restaurant could not accept your order: {notes}.{refund_note}",
        }

        Notification.objects.create(
            recipient=order.customer,
            title=f"Order Update: {order.get_status_display()}",
            message=status_labels.get(new_status, f"Order status changed to {new_status}."),
            notification_type=Notification.NotificationType.ORDER_UPDATE,
            related_order=order,
            link_url=f"/orders/{order.id}/track/"
        )

        return order
