"""
URL configuration for savorly_project.
Savorly - Premium Food Delivery Platform
"""

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.http import HttpResponse
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView
from django.views.static import serve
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
from notifications import views as notification_views
from support import views as support_views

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
    path('cart/tip/', cart_views.set_delivery_tip_view, name='set_delivery_tip'),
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
    path('orders/<int:order_id>/receipt/', order_views.order_receipt_view, name='order_receipt'),
    path('api/orders/<int:order_id>/status/', order_views.api_order_status, name='api_order_status'),

    # 4. Customer Accounts, Password Reset, Notifications & Support
    path('accounts/login/', account_views.login_view, name='login'),
    path('accounts/logout/', account_views.logout_view, name='logout'),
    path('accounts/register/', account_views.register_view, name='register'),
    path('accounts/password-reset/', auth_views.PasswordResetView.as_view(template_name='accounts/password_reset_form.html'), name='password_reset'),
    path('accounts/password-reset/done/', auth_views.PasswordResetDoneView.as_view(template_name='accounts/password_reset_done.html'), name='password_reset_done'),
    path('accounts/reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(template_name='accounts/password_reset_confirm.html'), name='password_reset_confirm'),
    path('accounts/reset/done/', auth_views.PasswordResetCompleteView.as_view(template_name='accounts/password_reset_complete.html'), name='password_reset_complete'),
    path('account/profile/', account_views.profile_view, name='customer_profile'),
    path('account/addresses/add/', account_views.add_address_view, name='add_address'),
    path('account/addresses/<int:address_id>/delete/', account_views.delete_address_view, name='delete_address'),
    path('restaurants/<int:restaurant_id>/toggle-favorite/', account_views.toggle_favorite_view, name='toggle_favorite'),
    path('notifications/', notification_views.notification_list_view, name='notification_list'),
    path('support/', support_views.support_center_view, name='support_center'),
    path('support/tickets/<int:ticket_id>/', support_views.support_ticket_detail_view, name='support_ticket_detail'),

    # 5. Reviews
    path('orders/<int:order_id>/review/', review_views.submit_review_view, name='submit_review'),

    # 6. Restaurant Partner Portal
    path('restaurant-portal/', restaurant_views.restaurant_portal_dashboard, name='restaurant_portal_dashboard'),
    path('restaurant-portal/orders/', restaurant_views.restaurant_portal_orders, name='restaurant_portal_orders'),
    path('restaurant-portal/orders/<int:order_id>/transition/', restaurant_views.restaurant_portal_transition_order, name='restaurant_portal_transition_order'),
    path('restaurant-portal/menu/', restaurant_views.restaurant_portal_menu, name='restaurant_portal_menu'),
    path('restaurant-portal/settings/', restaurant_views.restaurant_portal_settings, name='restaurant_portal_settings'),

    # 7. Delivery Partner Fleet Portal (+ common courier route aliases)
    path('delivery-portal/', delivery_views.delivery_portal_dashboard, name='delivery_portal_dashboard'),
    path('courier/', RedirectView.as_view(pattern_name='delivery_portal_dashboard', permanent=False), name='courier_alias'),
    path('courier-portal/', RedirectView.as_view(pattern_name='delivery_portal_dashboard', permanent=False), name='courier_portal_alias'),
    path('delivery/', RedirectView.as_view(pattern_name='delivery_portal_dashboard', permanent=False), name='delivery_alias'),
    path('favicon.ico', lambda request: HttpResponse(status=204)),
    path('delivery-portal/toggle-availability/', delivery_views.toggle_delivery_availability, name='toggle_delivery_availability'),
    path('delivery-portal/assignments/<int:assignment_id>/claim/', delivery_views.claim_delivery_view, name='claim_delivery'),
    path('delivery-portal/assignments/<int:assignment_id>/arrived/', delivery_views.arrived_at_kitchen_view, name='arrived_at_kitchen'),
    path('delivery-portal/assignments/<int:assignment_id>/pickup/', delivery_views.confirm_pickup_view, name='confirm_pickup'),
    path('delivery-portal/assignments/<int:assignment_id>/complete/', delivery_views.confirm_delivery_view, name='confirm_delivery'),
    path('delivery-portal/assignments/<int:assignment_id>/location/', delivery_views.update_rider_location_view, name='update_rider_location'),

    # 8. Platform Operations Hub
    path('admin-portal/', core_views.admin_portal_dashboard, name='admin_portal_dashboard'),
    path('admin-portal/reviews/<int:review_id>/moderate/', core_views.admin_moderate_review, name='admin_moderate_review'),
    path('admin-portal/partners/<int:profile_id>/toggle-approval/', core_views.admin_toggle_partner_approval, name='admin_toggle_partner_approval'),
    path('admin-portal/restaurants/<int:restaurant_id>/update/', core_views.admin_update_restaurant, name='admin_update_restaurant'),
    path('api/set-location/', core_views.api_set_location, name='api_set_location'),
    path('health/', core_views.health_check_view, name='health_check'),

    # 9. REST API Version 1
    path('api/v1/', include('core.api_urls')),

    # 10. OpenAPI & Swagger API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif getattr(settings, 'SERVE_MEDIA_IN_APP', True):
    urlpatterns += [
        re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
    ]
