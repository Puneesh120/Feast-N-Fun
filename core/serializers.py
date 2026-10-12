from decimal import Decimal
from rest_framework import serializers
from django.contrib.auth import authenticate

from accounts.models import User, SavedAddress
from restaurants.models import Restaurant, Cuisine, RestaurantHours
from menu.models import MenuCategory, MenuItem, MenuVariant, AddOn
from discovery.models import FoodCollection
from cart.models import Cart, CartItem, CartItemAddOn
from orders.models import Order, OrderItem, OrderItemAddOn
from delivery.models import DeliveryAssignment
from payments.models import Payment


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'role', 'phone_number']


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=6)
    first_name = serializers.CharField(required=False, default="")
    last_name = serializers.CharField(required=False, default="")
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.CUSTOMER)
    phone_number = serializers.CharField(required=False, default="")


class CuisineSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cuisine
        fields = ['id', 'name', 'slug', 'description']


class MenuItemSerializer(serializers.ModelSerializer):
    is_vegetarian = serializers.BooleanField(read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'name', 'slug', 'description', 'base_price',
            'preparation_time_minutes', 'dietary_type', 'is_vegetarian',
            'is_available', 'is_featured', 'calories'
        ]


class MenuCategorySerializer(serializers.ModelSerializer):
    items = MenuItemSerializer(many=True, read_only=True)

    class Meta:
        model = MenuCategory
        fields = ['id', 'name', 'slug', 'description', 'items']


class RestaurantListSerializer(serializers.ModelSerializer):
    cuisines = CuisineSerializer(many=True, read_only=True)
    delivery_estimate = serializers.CharField(source='delivery_estimate_display', read_only=True)

    class Meta:
        model = Restaurant
        fields = [
            'id', 'name', 'slug', 'tagline', 'price_tier', 'average_rating',
            'total_reviews', 'minimum_order_amount', 'base_delivery_fee',
            'cuisines', 'delivery_estimate', 'is_currently_open'
        ]


class RestaurantDetailSerializer(serializers.ModelSerializer):
    cuisines = CuisineSerializer(many=True, read_only=True)
    menu_categories = MenuCategorySerializer(many=True, read_only=True)
    delivery_estimate = serializers.CharField(source='delivery_estimate_display', read_only=True)

    class Meta:
        model = Restaurant
        fields = [
            'id', 'name', 'slug', 'tagline', 'description', 'price_tier',
            'street_address', 'city', 'postal_code', 'phone_number',
            'average_rating', 'total_reviews', 'minimum_order_amount',
            'base_delivery_fee', 'packaging_fee', 'cuisines',
            'delivery_estimate', 'is_currently_open', 'menu_categories'
        ]


class FoodCollectionSerializer(serializers.ModelSerializer):
    restaurants = RestaurantListSerializer(many=True, read_only=True)

    class Meta:
        model = FoodCollection
        fields = ['id', 'title', 'slug', 'subtitle', 'badge_label', 'restaurants']


class CartItemSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source='item.name', read_only=True)
    unit_price = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ['id', 'item', 'item_name', 'quantity', 'unit_price', 'line_total', 'special_instructions']


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    total_items = serializers.IntegerField(read_only=True)
    subtotal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    delivery_fee = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)
    packaging_charge = serializers.DecimalField(max_digits=6, decimal_places=2, read_only=True)
    estimated_tax = serializers.DecimalField(max_digits=8, decimal_places=2, read_only=True)

    class Meta:
        model = Cart
        fields = [
            'id', 'restaurant', 'restaurant_name', 'applied_coupon_code',
            'total_items', 'subtotal', 'delivery_fee', 'packaging_charge',
            'estimated_tax', 'items'
        ]


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            'id', 'item_name_snapshot', 'variant_name_snapshot',
            'unit_price_snapshot', 'quantity', 'line_total_snapshot',
            'special_instructions'
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    restaurant_name = serializers.CharField(source='restaurant.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'restaurant', 'restaurant_name', 'status',
            'status_display', 'recipient_name', 'delivery_street', 'delivery_city',
            'subtotal', 'packaging_charge', 'delivery_fee', 'tax_amount',
            'discount_amount', 'final_total', 'created_at', 'items'
        ]


class DeliveryAssignmentSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source='order.order_number', read_only=True)
    restaurant_name = serializers.CharField(source='order.restaurant.name', read_only=True)
    pickup_address = serializers.CharField(source='order.restaurant.street_address', read_only=True)
    dropoff_address = serializers.CharField(source='order.delivery_street', read_only=True)

    class Meta:
        model = DeliveryAssignment
        fields = [
            'id', 'order', 'order_number', 'restaurant_name', 'pickup_address',
            'dropoff_address', 'status', 'partner_fee', 'claimed_at', 'delivered_at'
        ]
