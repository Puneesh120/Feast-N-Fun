"""
URL configuration for savorly_project.
Savorly - Premium Food Delivery Platform
"""

from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

from discovery import views as discovery_views
from cart import views as cart_views
from orders import views as order_views
from accounts import views as account_views
from restaurants import views as restaurant_views
from delivery import views as delivery_views
from core import views as core_views
from reviews import views as review_views
from payments import views as payment_views

urlpatterns = [
    # Platform Operator Superuser Admin
    path('admin/', admin.site.urls),

    # 1. Customer Discovery & Exploration
    path('', discovery_views.landing_view, name='landing'),
    path('restaurants/', discovery_views.restaurant_list_view, name='restaurant_list'),
    path('restaurants/<slug:slug>/', discovery_views.restaurant_detail_view, name='restaurant_detail'),

    # 2. Cart & Checkout
    path('cart/', cart_views.cart_view, name='cart_view'),
    path('cart/add/', cart_views.add_to_cart_view, name='add_to_cart'),
    path('cart/items/<int:item_id>/update/', cart_views.update_cart_item_view, name='update_cart_item'),
    path('cart/coupon/apply/', cart_views.apply_coupon_view, name='apply_coupon'),
    path('cart/coupon/remove/', cart_views.remove_coupon_view, name='remove_coupon'),
    path('cart/clear/', cart_views.clear_cart_view, name='clear_cart'),
    path('checkout/', cart_views.checkout_view, name='checkout'),
    path('checkout/payment/', payment_views.checkout_payment_sheet_view, name='checkout_payment'),
    path('checkout/payment/auto-verify/', payment_views.checkout_payment_auto_verify_view, name='checkout_payment_auto_verify'),

    # 3. Orders & Real-time Tracking
    path('orders/<int:order_id>/pay/', payment_views.payment_checkout_view, name='payment_checkout'),
    path('orders/<int:order_id>/pay/auto-verify/', payment_views.order_payment_auto_verify_view, name='order_payment_auto_verify'),
    path('orders/<int:order_id>/track/', order_views.order_tracking_view, name='order_tracking'),
    path('orders/<int:order_id>/cancel/', order_views.cancel_order_view, name='cancel_order'),
    path('orders/history/', order_views.order_history_view, name='order_history'),
    path('orders/<int:order_id>/reorder/', order_views.reorder_view, name='reorder'),
    path('api/orders/<int:order_id>/status/', order_views.api_order_status, name='api_order_status'),

    # 4. Customer Accounts & Saved Addresses
    path('accounts/login/', account_views.login_view, name='login'),
    path('accounts/logout/', account_views.logout_view, name='logout'),
    path('accounts/register/', account_views.register_view, name='register'),
    path('account/profile/', account_views.profile_view, name='customer_profile'),
    path('account/addresses/add/', account_views.add_address_view, name='add_address'),
    path('account/addresses/<int:address_id>/delete/', account_views.delete_address_view, name='delete_address'),
    path('restaurants/<int:restaurant_id>/toggle-favorite/', account_views.toggle_favorite_view, name='toggle_favorite'),

    # 5. Reviews
    path('orders/<int:order_id>/review/', review_views.submit_review_view, name='submit_review'),

    # 6. Restaurant Partner Portal
    path('restaurant-portal/', restaurant_views.restaurant_portal_dashboard, name='restaurant_portal_dashboard'),
    path('restaurant-portal/orders/', restaurant_views.restaurant_portal_orders, name='restaurant_portal_orders'),
    path('restaurant-portal/orders/<int:order_id>/transition/', restaurant_views.restaurant_portal_transition_order, name='restaurant_portal_transition_order'),
    path('restaurant-portal/menu/', restaurant_views.restaurant_portal_menu, name='restaurant_portal_menu'),
    path('restaurant-portal/settings/', restaurant_views.restaurant_portal_settings, name='restaurant_portal_settings'),

    # 7. Delivery Partner Fleet Portal
    path('delivery-portal/', delivery_views.delivery_portal_dashboard, name='delivery_portal_dashboard'),
    path('delivery-portal/toggle-availability/', delivery_views.toggle_delivery_availability, name='toggle_delivery_availability'),
    path('delivery-portal/assignments/<int:assignment_id>/claim/', delivery_views.claim_delivery_view, name='claim_delivery'),
    path('delivery-portal/assignments/<int:assignment_id>/pickup/', delivery_views.confirm_pickup_view, name='confirm_pickup'),
    path('delivery-portal/assignments/<int:assignment_id>/complete/', delivery_views.confirm_delivery_view, name='confirm_delivery'),

    # 8. Platform Operations Hub
    path('admin-portal/', core_views.admin_portal_dashboard, name='admin_portal_dashboard'),
    path('admin-portal/reviews/<int:review_id>/moderate/', core_views.admin_moderate_review, name='admin_moderate_review'),
    path('api/set-location/', core_views.api_set_location, name='api_set_location'),

    # 9. REST API Version 1
    path('api/v1/', include('core.api_urls')),

    # 10. OpenAPI & Swagger API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
