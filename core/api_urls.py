from django.urls import path
from core import api_views

urlpatterns = [
    # Auth
    path('auth/register/', api_views.ApiRegisterView.as_view(), name='api_register'),
    path('auth/login/', api_views.ApiLoginView.as_view(), name='api_login'),
    path('auth/logout/', api_views.ApiLogoutView.as_view(), name='api_logout'),
    path('auth/me/', api_views.ApiMeView.as_view(), name='api_me'),

    # Discovery
    path('restaurants/', api_views.ApiRestaurantListView.as_view(), name='api_restaurants'),
    path('restaurants/<int:pk>/', api_views.ApiRestaurantDetailView.as_view(), name='api_restaurant_detail'),
    path('restaurants/<int:pk>/menu/', api_views.ApiRestaurantMenuView.as_view(), name='api_restaurant_menu'),
    path('search/', api_views.ApiSearchView.as_view(), name='api_search'),
    path('collections/', api_views.ApiCollectionsView.as_view(), name='api_collections'),

    # Cart
    path('cart/', api_views.ApiCartView.as_view(), name='api_cart'),
    path('cart/items/<int:pk>/', api_views.ApiCartItemDetailView.as_view(), name='api_cart_item'),

    # Checkout & Orders
    path('checkout/validate/', api_views.ApiCheckoutValidateView.as_view(), name='api_checkout_validate'),
    path('orders/', api_views.ApiOrderListCreateView.as_view(), name='api_orders'),
    path('orders/<int:pk>/', api_views.ApiOrderDetailView.as_view(), name='api_order_detail'),
    path('orders/<int:pk>/cancel/', api_views.ApiOrderCancelView.as_view(), name='api_order_cancel'),

    # Restaurant Dashboard
    path('restaurant-dashboard/orders/', api_views.ApiRestaurantOrdersView.as_view(), name='api_rest_orders'),
    path('restaurant-dashboard/orders/<int:pk>/status/', api_views.ApiRestaurantOrderStatusView.as_view(), name='api_rest_order_status'),

    # Delivery
    path('delivery/assignments/', api_views.ApiDeliveryAssignmentsView.as_view(), name='api_delivery_assignments'),
    path('delivery/assignments/<int:pk>/accept/', api_views.ApiDeliveryAcceptView.as_view(), name='api_delivery_accept'),
    path('delivery/assignments/<int:pk>/pickup/', api_views.ApiDeliveryPickupView.as_view(), name='api_delivery_pickup'),
    path('delivery/assignments/<int:pk>/complete/', api_views.ApiDeliveryCompleteView.as_view(), name='api_delivery_complete'),
]
