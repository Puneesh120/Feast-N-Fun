from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum

from delivery.models import DeliveryAssignment
from delivery.services import DeliveryService
from accounts.models import DeliveryPartnerProfile
from orders.models import Order


def _err_text(err):
    return "; ".join(err.messages) if hasattr(err, 'messages') else str(err)


@login_required
def delivery_portal_dashboard(request):
    if not request.user.is_delivery_partner() and not request.user.is_admin_role():
        messages.error(request, "Access restricted to Feast N Fun delivery partners.")
        return redirect('landing')

    profile, _ = DeliveryPartnerProfile.objects.get_or_create(user=request.user)

    # Active assignment currently assigned to this courier
    active_assignment = DeliveryAssignment.objects.filter(
        partner=request.user,
        status__in=[
            DeliveryAssignment.Status.ACCEPTED,
            DeliveryAssignment.Status.ARRIVED_AT_KITCHEN,
            DeliveryAssignment.Status.PICKED_UP,
            DeliveryAssignment.Status.EN_ROUTE
        ]
    ).select_related('order__restaurant', 'order__customer').first()

    # Pool of unassigned active deliveries (never show cancelled or rejected orders)
    available_assignments = DeliveryAssignment.objects.filter(
        status=DeliveryAssignment.Status.UNASSIGNED,
        partner__isnull=True,
    ).exclude(
        order__status__in=[Order.Status.CANCELLED, Order.Status.REJECTED]
    ).select_related('order__restaurant', 'order__customer').order_by('-created_at')

    # Completed runs
    completed_runs = DeliveryAssignment.objects.filter(
        partner=request.user,
        status=DeliveryAssignment.Status.DELIVERED
    ).select_related('order')

    total_earnings = completed_runs.aggregate(Sum('partner_fee'))['partner_fee__sum'] or 0

    context = {
        'profile': profile,
        'active_assignment': active_assignment,
        'available_assignments': available_assignments,
        'completed_count': completed_runs.count(),
        'total_earnings': total_earnings,
    }
    return render(request, 'delivery_portal/dashboard.html', context)


@login_required
def toggle_delivery_availability(request):
    if request.method == 'POST':
        profile = getattr(request.user, 'delivery_profile', None)
        if profile:
            profile.is_available = not profile.is_available
            profile.save(update_fields=['is_available', 'updated_at'])
            state = "Online & On Duty" if profile.is_available else "Offline"
            messages.info(request, f"Your courier status is now {state}.")
    return redirect('delivery_portal_dashboard')


@login_required
def claim_delivery_view(request, assignment_id):
    if request.method != 'POST':
        return redirect('delivery_portal_dashboard')

    try:
        assignment = DeliveryService.claim_assignment(assignment_id, request.user)
        messages.success(request, f"Successfully claimed delivery for Order #{assignment.order.order_number}!")
    except ValidationError as err:
        messages.error(request, _err_text(err))

    return redirect('delivery_portal_dashboard')


@login_required
def arrived_at_kitchen_view(request, assignment_id):
    if request.method != 'POST':
        return redirect('delivery_portal_dashboard')

    assignment = get_object_or_404(DeliveryAssignment, id=assignment_id)
    try:
        DeliveryService.confirm_arrived_at_kitchen(assignment, request.user)
        messages.success(request, f"Marked arrived at {assignment.order.restaurant.name} for #{assignment.order.order_number}.")
    except ValidationError as err:
        messages.error(request, _err_text(err))

    return redirect('delivery_portal_dashboard')


@login_required
def confirm_pickup_view(request, assignment_id):
    if request.method != 'POST':
        return redirect('delivery_portal_dashboard')

    assignment = get_object_or_404(DeliveryAssignment, id=assignment_id)
    try:
        DeliveryService.confirm_pickup(assignment, request.user)
        messages.success(request, f"Picked up #{assignment.order.order_number}! Now out for delivery to customer.")
    except ValidationError as err:
        messages.error(request, _err_text(err))

    return redirect('delivery_portal_dashboard')


@login_required
def confirm_delivery_view(request, assignment_id):
    if request.method != 'POST':
        return redirect('delivery_portal_dashboard')

    assignment = get_object_or_404(DeliveryAssignment, id=assignment_id)
    notes = request.POST.get('delivery_notes', 'Handed directly to customer').strip()
    delivery_pin = request.POST.get('delivery_pin', '').strip() or None
    proof_image = request.FILES.get('proof_of_delivery_image')

    try:
        if proof_image and proof_image.size <= 5 * 1024 * 1024:
            assignment.proof_of_delivery_image = proof_image
            assignment.save(update_fields=['proof_of_delivery_image', 'updated_at'])
        DeliveryService.confirm_delivery(assignment, request.user, notes=notes, delivery_pin=delivery_pin)
        messages.success(request, f"Order #{assignment.order.order_number} marked DELIVERED! Payment of ₹{assignment.partner_fee} credited.")
    except ValidationError as err:
        messages.error(request, _err_text(err))

    return redirect('delivery_portal_dashboard')


@login_required
def update_rider_location_view(request, assignment_id):
    from decimal import Decimal, InvalidOperation
    from django.http import JsonResponse
    if request.method != 'POST':
        return JsonResponse({'success': False}, status=405)

    assignment = get_object_or_404(DeliveryAssignment, id=assignment_id)
    if assignment.partner != request.user and not request.user.is_admin_role():
        return JsonResponse({'success': False, 'error': 'Forbidden'}, status=403)

    try:
        lat = Decimal(str(request.POST.get('latitude', '')).strip()).quantize(Decimal('0.000001'))
        lng = Decimal(str(request.POST.get('longitude', '')).strip()).quantize(Decimal('0.000001'))
    except (InvalidOperation, ValueError):
        return JsonResponse({'success': False, 'error': 'Invalid coordinates'}, status=400)

    DeliveryService.record_location(assignment, lat, lng)
    profile = getattr(request.user, 'delivery_profile', None)
    if profile:
        profile.current_latitude = lat
        profile.current_longitude = lng
        profile.save(update_fields=['current_latitude', 'current_longitude', 'updated_at'])
    return JsonResponse({'success': True, 'latitude': str(lat), 'longitude': str(lng)})
