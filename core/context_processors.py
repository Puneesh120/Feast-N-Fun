from django.apps import apps


def savorly_context(request):
    """
    Global context processor injecting user role flags, cart counts,
    and platform branding attributes.
    """
    user = request.user
    customer_location = request.session.get('customer_location') or request.COOKIES.get('savorly_location') or 'Indiranagar, Bengaluru'
    context = {
        'PLATFORM_NAME': 'Feast N Fun',
        'PLATFORM_TAGLINE': 'Good food. Beautifully delivered.',
        'customer_location': customer_location,
        'cart_item_count': 0,
        'cart_total': 0,
        'unread_notifications_count': 0,
        'user_role': 'ANONYMOUS',
        'is_customer': False,
        'is_restaurant_staff': False,
        'is_delivery_partner': False,
        'is_platform_admin': False,
        'user_restaurant': None,
    }

    if user.is_authenticated:
        role = getattr(user, 'role', 'CUSTOMER')
        context['user_role'] = role
        context['is_customer'] = (role == 'CUSTOMER')
        context['is_restaurant_staff'] = (role == 'RESTAURANT_STAFF')
        context['is_delivery_partner'] = (role == 'DELIVERY_PARTNER')
        context['is_platform_admin'] = (role == 'ADMIN' or user.is_staff or user.is_superuser)

        # Unread notifications
        try:
            Notification = apps.get_model('notifications', 'Notification')
            context['unread_notifications_count'] = Notification.objects.filter(
                recipient=user, is_read=False
            ).count()
        except Exception:
            pass

        # Restaurant staff outlet association
        if role == 'RESTAURANT_STAFF':
            try:
                RestaurantStaff = apps.get_model('restaurants', 'RestaurantStaff')
                staff_record = RestaurantStaff.objects.filter(user=user).select_related('restaurant').first()
                if staff_record:
                    context['user_restaurant'] = staff_record.restaurant
            except Exception:
                pass

    # Cart item count
    try:
        Cart = apps.get_model('cart', 'Cart')
        cart = None
        if user.is_authenticated:
            cart = Cart.objects.filter(user=user).first()
        elif request.session.session_key:
            cart = Cart.objects.filter(session_key=request.session.session_key).first()

        if cart:
            context['cart_item_count'] = cart.total_items
            context['cart_total'] = cart.subtotal
    except Exception:
        pass

    return context
