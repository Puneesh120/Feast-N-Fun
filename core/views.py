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

    # Recent Orders across platform
    recent_platform_orders = Order.objects.select_related('restaurant', 'customer').order_by('-created_at')[:10]

    # Active Promotions
    active_coupons = Coupon.objects.all().order_by('-created_at')[:6]

    # Recent Reviews for Moderation
    recent_reviews = Review.objects.select_related('customer', 'restaurant', 'order').order_by('-created_at')[:6]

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

    return redirect('admin_portal_dashboard')


import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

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

