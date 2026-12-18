from decimal import Decimal
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, Avg
from django.utils import timezone
from django.core.exceptions import ValidationError

from restaurants.models import Restaurant, RestaurantStaff
from orders.models import Order
from orders.services import OrderService
from menu.models import MenuItem, MenuCategory


def get_staff_restaurant(user):
    """
    Returns the restaurant managed by the logged-in staff user or first active restaurant for admin.
    """
    if user.is_admin_role():
        return Restaurant.objects.first()

    staff_assoc = RestaurantStaff.objects.filter(user=user, is_active=True).select_related('restaurant').first()
    if staff_assoc:
        return staff_assoc.restaurant
    return None


@login_required
def restaurant_portal_dashboard(request):
    restaurant = get_staff_restaurant(request.user)
    if not restaurant:
        messages.error(request, "You are not associated with any active restaurant kitchen.")
        return redirect('landing')

    today = timezone.now().date()
    today_orders = Order.objects.filter(restaurant=restaurant, created_at__date=today)
    
    pending_orders = Order.objects.filter(restaurant=restaurant, status=Order.Status.PLACED)
    in_kitchen_orders = Order.objects.filter(restaurant=restaurant, status__in=[Order.Status.CONFIRMED, Order.Status.PREPARING])
    ready_orders = Order.objects.filter(restaurant=restaurant, status=Order.Status.READY_FOR_PICKUP)

    today_revenue = today_orders.filter(status=Order.Status.DELIVERED).aggregate(Sum('final_total'))['final_total__sum'] or Decimal('0.00')
    avg_order_val = today_orders.aggregate(Avg('final_total'))['final_total__avg'] or Decimal('0.00')

    recent_orders = Order.objects.filter(restaurant=restaurant).order_by('-created_at')[:8]

    context = {
        'restaurant': restaurant,
        'pending_count': pending_orders.count(),
        'in_kitchen_count': in_kitchen_orders.count(),
        'ready_count': ready_orders.count(),
        'today_total_orders': today_orders.count(),
        'today_revenue': today_revenue,
        'avg_order_val': avg_order_val,
        'recent_orders': recent_orders,
    }
    return render(request, 'restaurant_portal/dashboard.html', context)


@login_required
def restaurant_portal_orders(request):
    restaurant = get_staff_restaurant(request.user)
    if not restaurant:
        messages.error(request, "Unauthorized access.")
        return redirect('landing')

    status_filter = request.GET.get('status', 'ACTIVE')
    orders = Order.objects.filter(restaurant=restaurant).select_related('customer', 'saved_address').prefetch_related('items__addons').order_by('-created_at')

    if status_filter == 'ACTIVE':
        orders = orders.filter(status__in=[Order.Status.PLACED, Order.Status.CONFIRMED, Order.Status.PREPARING, Order.Status.READY_FOR_PICKUP])
    elif status_filter != 'ALL':
        orders = orders.filter(status=status_filter)

    context = {
        'restaurant': restaurant,
        'orders': orders,
        'selected_status': status_filter,
    }
    return render(request, 'restaurant_portal/orders.html', context)


@login_required
def restaurant_portal_transition_order(request, order_id):
    if request.method != 'POST':
        return redirect('restaurant_portal_orders')

    restaurant = get_staff_restaurant(request.user)
    order = get_object_or_404(Order, id=order_id, restaurant=restaurant)
    new_status = request.POST.get('new_status')
    notes = request.POST.get('notes', '')
    prep_mins_raw = request.POST.get('prep_time_minutes')

    try:
        if prep_mins_raw:
            import datetime
            prep_mins = max(10, min(90, int(prep_mins_raw)))
            order.prep_time_minutes = prep_mins
            order.estimated_delivery_time = timezone.now() + datetime.timedelta(minutes=prep_mins + 15)
            order.save(update_fields=['prep_time_minutes', 'estimated_delivery_time', 'updated_at'])

        OrderService.transition_order_status(
            order=order,
            new_status=new_status,
            user=request.user,
            notes=notes
        )
        messages.success(request, f"Order #{order.order_number} moved to {order.get_status_display()}.")
    except ValidationError as err:
        messages.error(request, str(err))

    return redirect('restaurant_portal_orders')


@login_required
def restaurant_portal_menu(request):
    restaurant = get_staff_restaurant(request.user)
    if not restaurant:
        return redirect('landing')

    categories = restaurant.menu_categories.all().prefetch_related('items')

    # Create category
    if request.method == 'POST' and 'create_category' in request.POST:
        cat_name = request.POST.get('category_name', '').strip()
        if cat_name:
            MenuCategory.objects.create(restaurant=restaurant, name=cat_name, display_order=categories.count() + 1)
            messages.success(request, f"Category '{cat_name}' created.")
        return redirect('restaurant_portal_menu')

    # Toggle dish stock status
    if request.method == 'POST' and 'toggle_dish_id' in request.POST:
        dish_id = request.POST.get('toggle_dish_id')
        dish = get_object_or_404(MenuItem, id=dish_id, restaurant=restaurant)
        dish.is_available = not dish.is_available
        dish.save(update_fields=['is_available', 'updated_at'])
        state = "Available" if dish.is_available else "Sold Out"
        messages.success(request, f"'{dish.name}' is now marked as {state}.")
        return redirect('restaurant_portal_menu')

    # Delete dish
    if request.method == 'POST' and 'delete_dish_id' in request.POST:
        dish_id = request.POST.get('delete_dish_id')
        dish = get_object_or_404(MenuItem, id=dish_id, restaurant=restaurant)
        dish_name = dish.name
        dish.delete()
        messages.info(request, f"Removed '{dish_name}' from menu.")
        return redirect('restaurant_portal_menu')

    # Edit existing dish
    if request.method == 'POST' and 'edit_dish_id' in request.POST:
        dish = get_object_or_404(MenuItem, id=request.POST.get('edit_dish_id'), restaurant=restaurant)
        dish.name = request.POST.get('name', dish.name).strip()
        dish.description = request.POST.get('description', dish.description).strip()
        dish.base_price = Decimal(request.POST.get('base_price', str(dish.base_price)))
        dish.preparation_time_minutes = int(request.POST.get('prep_time', dish.preparation_time_minutes))
        dish.dietary_type = request.POST.get('dietary_type', dish.dietary_type)
        uploaded_img = request.FILES.get('image')
        if uploaded_img and uploaded_img.size <= 5 * 1024 * 1024:
            dish.image = uploaded_img
        dish.save()
        messages.success(request, f"Updated '{dish.name}'.")
        return redirect('restaurant_portal_menu')

    # Add new dish
    if request.method == 'POST' and 'create_dish' in request.POST:
        cat_id = request.POST.get('category_id')
        name = request.POST.get('name', '').strip()
        desc = request.POST.get('description', '').strip()
        price = Decimal(request.POST.get('base_price', '150.00'))
        prep = int(request.POST.get('prep_time', 15))
        dietary = request.POST.get('dietary_type', MenuItem.DietaryType.VEG)
        uploaded_img = request.FILES.get('image')

        category = get_object_or_404(MenuCategory, id=cat_id, restaurant=restaurant)
        new_dish = MenuItem.objects.create(
            restaurant=restaurant,
            category=category,
            name=name,
            description=desc,
            base_price=price,
            preparation_time_minutes=prep,
            dietary_type=dietary,
            is_available=True
        )
        if uploaded_img and uploaded_img.size <= 5 * 1024 * 1024:
            new_dish.image = uploaded_img
            new_dish.save(update_fields=['image', 'updated_at'])
        messages.success(request, f"Added '{name}' to menu under {category.name}.")
        return redirect('restaurant_portal_menu')

    context = {
        'restaurant': restaurant,
        'categories': categories,
    }
    return render(request, 'restaurant_portal/menu_manager.html', context)


@login_required
def restaurant_portal_settings(request):
    restaurant = get_staff_restaurant(request.user)
    if not restaurant:
        return redirect('landing')

    if request.method == 'POST':
        restaurant.is_accepting_orders = request.POST.get('is_accepting_orders') == 'on'
        restaurant.minimum_order_amount = Decimal(request.POST.get('minimum_order_amount', '15.00'))
        restaurant.base_delivery_fee = Decimal(request.POST.get('base_delivery_fee', '2.99'))
        restaurant.packaging_fee = Decimal(request.POST.get('packaging_fee', '1.00'))
        restaurant.save()
        messages.success(request, "Kitchen settings and operating rules updated.")
        return redirect('restaurant_portal_settings')

    return render(request, 'restaurant_portal/settings.html', {'restaurant': restaurant})
