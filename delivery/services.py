from decimal import Decimal
from django.db import transaction
from django.core.exceptions import ValidationError
from delivery.models import DeliveryAssignment, DeliveryLocationUpdate
from accounts.models import User
from notifications.models import Notification


class DeliveryService:
    @classmethod
    @transaction.atomic
    def claim_assignment(cls, assignment_id, partner_user):
        """
        Concurrency-safe claiming of a delivery assignment using select_for_update().
        Prevents race conditions where two couriers attempt to claim simultaneously.
        """
        if not partner_user.is_delivery_partner() and not partner_user.is_admin_role():
            raise ValidationError("User is not registered as a delivery partner.")

        profile = getattr(partner_user, 'delivery_profile', None)
        if profile and not profile.is_approved:
            raise ValidationError("Delivery partner account is pending admin verification.")

        # Concurrency lock on assignment
        assignment = DeliveryAssignment.objects.select_for_update().filter(id=assignment_id).first()
        if not assignment:
            raise ValidationError("Delivery assignment not found.")

        if assignment.status != DeliveryAssignment.Status.UNASSIGNED or assignment.partner is not None:
            raise ValidationError("This delivery assignment has already been claimed by another courier.")

        assignment.accept_by_partner(partner_user)
        # Record initial GPS waypoint (Captain heading toward restaurant)
        rest = assignment.order.restaurant
        r_lat = rest.latitude or Decimal('12.971600')
        r_lng = rest.longitude or Decimal('77.594600')
        DeliveryLocationUpdate.objects.create(
            assignment=assignment,
            latitude=r_lat - Decimal('0.008500'),
            longitude=r_lng - Decimal('0.007200'),
        )

        # Notify customer
        Notification.objects.create(
            recipient=assignment.order.customer,
            title="Courier Assigned",
            message=f"Courier {partner_user.first_name or partner_user.username} has been assigned to pick up your order.",
            notification_type=Notification.NotificationType.DELIVERY_ALERT,
            related_order=assignment.order,
            link_url=f"/orders/{assignment.order.id}/track/"
        )

        return assignment

    @classmethod
    @transaction.atomic
    def confirm_arrived_at_kitchen(cls, assignment, partner_user):
        if assignment.partner != partner_user and not partner_user.is_admin_role():
            raise ValidationError("You are not authorized for this assignment.")
        if assignment.status != DeliveryAssignment.Status.ACCEPTED:
            raise ValidationError("Assignment must be in Accepted state to mark arrived at kitchen.")
        assignment.mark_arrived_at_kitchen()
        rest = assignment.order.restaurant
        DeliveryLocationUpdate.objects.create(
            assignment=assignment,
            latitude=rest.latitude or Decimal('12.971600'),
            longitude=rest.longitude or Decimal('77.594600'),
        )
        Notification.objects.create(
            recipient=assignment.order.customer,
            title="Captain at Restaurant",
            message=f"Captain {partner_user.first_name or partner_user.username} has arrived at {rest.name} to collect your order.",
            notification_type=Notification.NotificationType.DELIVERY_ALERT,
            related_order=assignment.order,
            link_url=f"/orders/{assignment.order.id}/track/"
        )
        return assignment

    @classmethod
    @transaction.atomic
    def confirm_pickup(cls, assignment, partner_user):
        if assignment.partner != partner_user and not partner_user.is_admin_role():
            raise ValidationError("You are not authorized for this assignment.")
        assignment.confirm_pickup()
        rest = assignment.order.restaurant
        DeliveryLocationUpdate.objects.create(
            assignment=assignment,
            latitude=rest.latitude or Decimal('12.971600'),
            longitude=rest.longitude or Decimal('77.594600'),
        )
        return assignment

    @classmethod
    @transaction.atomic
    def confirm_delivery(cls, assignment, partner_user, notes="", delivery_pin=None):
        if assignment.partner != partner_user and not partner_user.is_admin_role():
            raise ValidationError("You are not authorized for this assignment.")
        order = assignment.order
        if delivery_pin is not None and order.delivery_pin:
            if str(delivery_pin).strip() != str(order.delivery_pin).strip():
                raise ValidationError("Invalid 4-digit customer delivery PIN. Please confirm the PIN with the customer.")
        assignment.confirm_delivered(notes=notes)
        profile = getattr(partner_user, 'delivery_profile', None)
        if profile:
            profile.total_deliveries += 1
            profile.save(update_fields=['total_deliveries', 'updated_at'])
        DeliveryLocationUpdate.objects.create(
            assignment=assignment,
            latitude=order.delivery_latitude or Decimal('12.978400'),
            longitude=order.delivery_longitude or Decimal('77.640800'),
        )
        return assignment

    @classmethod
    def record_location(cls, assignment, latitude, longitude):
        return DeliveryLocationUpdate.objects.create(
            assignment=assignment,
            latitude=latitude,
            longitude=longitude
        )
