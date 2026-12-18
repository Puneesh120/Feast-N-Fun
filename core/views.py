from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, Avg

from orders.models import Order
from restaurants.models import Restaurant
from accounts.models import User, DeliveryPartnerProfile
from promotions.models import Coupon
from reviews.models import Review
from support.models import SupportTicket, AuditLog


@login_required
def admin_portal_dashboard(request):
    if not request.user.is_admin_role():
        messages.error(request, "Access restricted to Feast N Fun Platform Administrators.")
        return redirect('landing')

    # Platform Analytics Metrics
    total_orders = Order.objects.count()
    completed_orders = Order.objects.filter(status=Order.Status.DELIVERED)
    gmv = completed_orders.aggregate(Sum('final_total'))['final_total__sum'] or Decimal('0.00')
    avg_ticket = completed_orders.aggregate(Avg('final_total'))['final_total__avg'] or Decimal('0.00')

    active_restaurants = Restaurant.objects.filter(is_active=True).count()
    active_couriers = DeliveryPartnerProfile.objects.filter(is_approved=True).count()
    platform_avg_rating = Restaurant.objects.aggregate(Avg('average_rating'))['average_rating__avg'] or Decimal('4.8')

    recent_platform_orders = Order.objects.select_related('restaurant', 'customer').order_by('-created_at')[:10]
    active_coupons = Coupon.objects.all().order_by('-created_at')[:6]
    recent_reviews = Review.objects.select_related('customer', 'restaurant', 'order').order_by('-created_at')[:6]
    partner_profiles = DeliveryPartnerProfile.objects.select_related('user').order_by('is_approved', '-created_at')[:12]
    managed_restaurants = Restaurant.objects.all().order_by('-is_active', 'name')
    open_tickets = SupportTicket.objects.exclude(status=SupportTicket.Status.CLOSED).select_related('user', 'order')[:8]
    audit_logs = AuditLog.objects.select_related('user').all()[:10]

    context = {
        'gmv': gmv,
        'total_orders': total_orders,
        'completed_orders_count': completed_orders.count(),
        'avg_ticket': avg_ticket,
        'active_restaurants': active_restaurants,
        'active_couriers': active_couriers,
        'platform_avg_rating': round(platform_avg_rating, 2),
        'recent_orders': recent_platform_orders,
        'active_coupons': active_coupons,
        'recent_reviews': recent_reviews,
        'partner_profiles': partner_profiles,
        'managed_restaurants': managed_restaurants,
        'open_tickets': open_tickets,
        'audit_logs': audit_logs,
    }
    return render(request, 'admin_portal/dashboard.html', context)


@login_required
def admin_moderate_review(request, review_id):
    if not request.user.is_admin_role():
        return redirect('landing')

    if request.method == 'POST':
        review = get_object_or_404(Review, id=review_id)
        action = request.POST.get('action')
        if action == 'APPROVE':
            review.moderation_status = Review.ModerationStatus.APPROVED
            messages.success(request, f"Review #{review.id} approved.")
        elif action == 'REJECT':
            review.moderation_status = Review.ModerationStatus.REJECTED
            messages.warning(request, f"Review #{review.id} rejected and hidden.")
        review.save()
        AuditLog.objects.create(
            user=request.user,
            action=f"REVIEW_{action}",
            resource_type="Review",
            resource_id=str(review.id),
            details=f"Moderated review #{review.id} on {review.restaurant.name}",
            ip_address=request.META.get('REMOTE_ADDR'),
        )

    return redirect('admin_portal_dashboard')


@login_required
def admin_toggle_partner_approval(request, profile_id):
    if not request.user.is_admin_role():
        return redirect('landing')

    if request.method == 'POST':
        profile = get_object_or_404(DeliveryPartnerProfile, id=profile_id)
        profile.is_approved = not profile.is_approved
        if not profile.is_approved:
            profile.is_available = False
        profile.save(update_fields=['is_approved', 'is_available', 'updated_at'])
        AuditLog.objects.create(
            user=request.user,
            action="PARTNER_APPROVED" if profile.is_approved else "PARTNER_SUSPENDED",
            resource_type="DeliveryPartnerProfile",
            resource_id=str(profile.id),
            details=f"Partner {profile.user.username} approval -> {profile.is_approved}",
            ip_address=request.META.get('REMOTE_ADDR'),
        )
        messages.success(request, f"Courier {profile.user.username} is now {'Approved' if profile.is_approved else 'Suspended'}.")

    return redirect('admin_portal_dashboard')


@login_required
def admin_update_restaurant(request, restaurant_id):
    if not request.user.is_admin_role():
        return redirect('landing')

    if request.method == 'POST':
        rest = get_object_or_404(Restaurant, id=restaurant_id)
        action = request.POST.get('action', 'toggle_active')
        if action == 'commission':
            try:
                rate = max(Decimal('0.00'), min(Decimal('40.00'), Decimal(request.POST.get('commission_percentage', '15.00'))))
                rest.commission_percentage = rate.quantize(Decimal('0.01'))
                rest.save(update_fields=['commission_percentage', 'updated_at'])
                AuditLog.objects.create(
                    user=request.user,
                    action="RESTAURANT_COMMISSION_UPDATED",
                    resource_type="Restaurant",
                    resource_id=str(rest.id),
                    details=f"Commission for {rest.name} set to {rest.commission_percentage}%",
                    ip_address=request.META.get('REMOTE_ADDR'),
                )
                messages.success(request, f"Commission for {rest.name} updated to {rest.commission_percentage}%.")
            except Exception:
                messages.error(request, "Invalid commission rate.")
        else:
            rest.is_active = not rest.is_active
            rest.save(update_fields=['is_active', 'updated_at'])
            AuditLog.objects.create(
                user=request.user,
                action="RESTAURANT_ACTIVATED" if rest.is_active else "RESTAURANT_SUSPENDED",
                resource_type="Restaurant",
                resource_id=str(rest.id),
                details=f"{rest.name} active state -> {rest.is_active}",
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            messages.info(request, f"{rest.name} is now {'Active' if rest.is_active else 'Suspended'}.")

    return redirect('admin_portal_dashboard')


import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

def health_check_view(request):
    return JsonResponse({'status': 'ok', 'service': 'Feast N Fun'})


@csrf_exempt
def api_set_location(request):
    """
    Sets customer selected/detected location in session and cookie.
    """
    if request.method == 'POST':
        location = ''
        try:
            data = json.loads(request.body.decode('utf-8'))
            location = data.get('location', '').strip()
        except Exception:
            location = request.POST.get('location', '').strip()

        if location:
            request.session['customer_location'] = location
            response = JsonResponse({'success': True, 'location': location})
            response.set_cookie('savorly_location', location, max_age=365*24*3600, samesite='Lax')
            return response
    return JsonResponse({'success': False, 'error': 'Invalid request'}, status=400)

