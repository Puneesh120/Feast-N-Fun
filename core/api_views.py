from rest_framework import status, permissions, views, generics
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth import authenticate, logout
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.core.exceptions import ValidationError
from drf_spectacular.utils import extend_schema, OpenApiResponse

from accounts.models import User, SavedAddress
from restaurants.models import Restaurant
from discovery.models import FoodCollection
from cart.models import CartItem
from cart.services import CartService
from orders.models import Order
from orders.services import OrderService
from delivery.models import DeliveryAssignment
from delivery.services import DeliveryService
from payments.models import Payment

from core.serializers import (
    UserSerializer, RegisterSerializer, RestaurantListSerializer,
    RestaurantDetailSerializer, MenuCategorySerializer,
    FoodCollectionSerializer, CartSerializer, OrderSerializer,
    DeliveryAssignmentSerializer
)


# --- AUTHENTICATION APIS ---

class ApiRegisterView(views.APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(request=RegisterSerializer, responses={201: UserSerializer})
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
            if User.objects.filter(username=data['username']).exists():
                return Response({'error': 'Username already taken'}, status=status.HTTP_400_BAD_REQUEST)
            if User.objects.filter(email=data['email']).exists():
                return Response({'error': 'Email already registered'}, status=status.HTTP_400_BAD_REQUEST)

            requested_role = data.get('role', User.Role.CUSTOMER)
            if requested_role not in (User.Role.CUSTOMER, User.Role.DELIVERY_PARTNER):
                return Response({'error': 'Public signup is restricted to Customer or Delivery Partner accounts.'}, status=status.HTTP_403_FORBIDDEN)
            user = User.objects.create_user(
                username=data['username'],
                email=data['email'],
                password=data['password'],
                first_name=data.get('first_name', ''),
                last_name=data.get('last_name', ''),
                role=requested_role,
                phone_number=data.get('phone_number', '')
            )
            if requested_role == User.Role.CUSTOMER:
                from accounts.models import CustomerProfile
                CustomerProfile.objects.get_or_create(user=user)
            elif requested_role == User.Role.DELIVERY_PARTNER:
                from accounts.models import DeliveryPartnerProfile
                DeliveryPartnerProfile.objects.get_or_create(user=user, defaults={'is_approved': False, 'is_available': False})
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                'token': token.key,
                'user': UserSerializer(user).data
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ApiLoginView(views.APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={200: OpenApiResponse(description="Token & User profile")})
    def post(self, request):
        username = request.data.get('username')
        password = request.data.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            token, _ = Token.objects.get_or_create(user=user)
            return Response({
                'token': token.key,
                'user': UserSerializer(user).data
            })
        return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)


class ApiLogoutView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description="Logged out")})
    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        logout(request)
        return Response({'message': 'Successfully logged out'})


class ApiMeView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: UserSerializer})
    def get(self, request):
        return Response(UserSerializer(request.user).data)


# --- DISCOVERY APIS ---

class ApiRestaurantListView(generics.ListAPIView):
    serializer_class = RestaurantListSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None

    def get_queryset(self):
        qs = Restaurant.objects.filter(is_active=True).prefetch_related('cuisines')
        q = self.request.query_params.get('q')
        cuisine = self.request.query_params.get('cuisine')
        dietary = self.request.query_params.get('dietary')

        if q:
            qs = qs.filter(Q(name__icontains=q) | Q(description__icontains=q) | Q(menu_items__name__icontains=q)).distinct()
        if cuisine:
            qs = qs.filter(cuisines__slug=cuisine)
        if dietary:
            qs = qs.filter(menu_items__dietary_type=dietary, menu_items__is_available=True).distinct()
        return qs


class ApiRestaurantDetailView(generics.RetrieveAPIView):
    queryset = Restaurant.objects.filter(is_active=True)
    serializer_class = RestaurantDetailSerializer
    permission_classes = [permissions.AllowAny]


class ApiRestaurantMenuView(views.APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={200: MenuCategorySerializer(many=True)})
    def get(self, request, pk):
        restaurant = get_object_or_404(Restaurant, pk=pk, is_active=True)
        categories = restaurant.menu_categories.filter(is_active=True).prefetch_related('items')
        serializer = MenuCategorySerializer(categories, many=True)
        return Response(serializer.data)


class ApiSearchView(views.APIView):
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={200: OpenApiResponse(description="Search restaurants and dishes")})
    def get(self, request):
        q = request.query_params.get('q', '').strip()
        if not q:
            return Response({'restaurants': [], 'dishes': []})
        from menu.models import MenuItem
        from discovery.models import SearchHistory
        from core.serializers import MenuItemSerializer

        restaurants = Restaurant.objects.filter(
            is_active=True
        ).filter(
            Q(name__icontains=q) | Q(description__icontains=q) | Q(cuisines__name__icontains=q) | Q(menu_items__name__icontains=q)
        ).distinct()[:20]

        dishes = MenuItem.objects.filter(
            is_available=True, restaurant__is_active=True
        ).filter(
            Q(name__icontains=q) | Q(description__icontains=q) | Q(category__name__icontains=q)
        ).select_related('restaurant')[:30]

        SearchHistory.objects.create(
            user=request.user if request.user.is_authenticated else None,
            session_key=request.session.session_key or '',
            query_text=q,
            results_count=restaurants.count()
        )
        return Response({
            'query': q,
            'restaurants': [
                {
                    'id': r.id,
                    'name': r.name,
                    'slug': r.slug,
                    'average_rating': str(r.average_rating),
                    'delivery_estimate': r.delivery_estimate_display,
                    'cover_image': r.cover_image.url if r.cover_image else '',
                }
                for r in restaurants[:8]
            ],
            'dishes': [
                {
                    'id': d.id,
                    'name': d.name,
                    'base_price': str(d.base_price),
                    'dietary_type': d.dietary_type,
                    'restaurant_name': d.restaurant.name,
                    'restaurant_slug': d.restaurant.slug,
                    'image': d.image.url if d.image else '',
                }
                for d in dishes[:10]
            ],
        })


class ApiCollectionsView(generics.ListAPIView):
    queryset = FoodCollection.objects.filter(is_active=True).prefetch_related('restaurants__cuisines')
    serializer_class = FoodCollectionSerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None


# --- CART APIS ---

class ApiCartView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def _get_cart(self, request):
        if request.user.is_authenticated:
            return CartService.get_or_create_cart(user=request.user)
        session_key = request.session.session_key or 'api_session'
        return CartService.get_or_create_cart(session_key=session_key)

    @extend_schema(responses={200: CartSerializer})
    def get(self, request):
        cart = self._get_cart(request)
        return Response(CartSerializer(cart).data)

    @extend_schema(responses={201: CartSerializer})
    def post(self, request):
        cart = self._get_cart(request)
        item_id = request.data.get('item_id')
        quantity = int(request.data.get('quantity', 1))
        variant_id = request.data.get('variant_id')
        addon_ids = request.data.get('addon_ids', [])
        instructions = request.data.get('instructions', '')

        success, cart_item, error = CartService.add_to_cart(
            cart=cart,
            item_id=item_id,
            quantity=quantity,
            variant_id=variant_id,
            addon_ids=addon_ids,
            instructions=instructions
        )

        if not success:
            return Response({'error': error}, status=status.HTTP_400_BAD_REQUEST)
        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED)


class ApiCartItemDetailView(views.APIView):
    permission_classes = [permissions.AllowAny]

    def _get_caller_cart(self, request):
        if request.user.is_authenticated:
            return CartService.get_or_create_cart(user=request.user)
        session_key = request.session.session_key or 'api_session'
        return CartService.get_or_create_cart(session_key=session_key)

    @extend_schema(responses={200: CartSerializer})
    def patch(self, request, pk):
        cart = self._get_caller_cart(request)
        item = get_object_or_404(CartItem, pk=pk, cart=cart)
        quantity = request.data.get('quantity')
        if quantity is not None:
            if int(quantity) <= 0:
                item.delete()
            else:
                item.quantity = min(20, int(quantity))
                item.save()
        return Response(CartSerializer(cart).data)

    @extend_schema(responses={200: CartSerializer})
    def delete(self, request, pk):
        cart = self._get_caller_cart(request)
        item = get_object_or_404(CartItem, pk=pk, cart=cart)
        item.delete()
        if not cart.items.exists():
            cart.restaurant = None
            cart.save()
        return Response(CartSerializer(cart).data)


# --- CHECKOUT & ORDERS APIS ---

class ApiCheckoutValidateView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description="Cart financial breakdown")})
    def post(self, request):
        cart = CartService.get_or_create_cart(user=request.user)
        if not cart.items.exists():
            return Response({'error': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)

        totals = CartService.calculate_totals(cart)
        return Response({
            'is_valid': True,
            'totals': {
                'subtotal': str(totals['subtotal']),
                'delivery_fee': str(totals['delivery_fee']),
                'packaging_charge': str(totals['packaging_charge']),
                'tax_amount': str(totals['tax_amount']),
                'discount_amount': str(totals['discount_amount']),
                'final_total': str(totals['final_total']),
            }
        })


class ApiOrderListCreateView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OrderSerializer(many=True)})
    def get(self, request):
        orders = Order.objects.filter(customer=request.user).order_by('-created_at')
        return Response(OrderSerializer(orders, many=True).data)

    @extend_schema(responses={201: OrderSerializer})
    def post(self, request):
        cart = CartService.get_or_create_cart(user=request.user)
        address_id = request.data.get('address_id')
        payment_method = request.data.get('payment_method', Payment.Method.MOCK_GATEWAY)
        notes = request.data.get('customer_notes', '')

        address = get_object_or_404(SavedAddress, id=address_id, user=request.user)
        try:
            order = OrderService.create_order_from_cart(
                cart=cart,
                customer=request.user,
                address_obj=address,
                payment_method=payment_method,
                customer_notes=notes
            )
            return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ApiOrderDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        user = self.request.user
        if user.is_admin_role():
            return Order.objects.all()
        return Order.objects.filter(
            Q(customer=user) |
            Q(restaurant__staff_members__user=user, restaurant__staff_members__is_active=True) |
            Q(delivery_assignment__partner=user)
        ).distinct()


class ApiOrderCancelView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OrderSerializer})
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        if order.customer != request.user and not request.user.is_admin_role():
            return Response({'error': 'You are not authorized to cancel this order.'}, status=status.HTTP_403_FORBIDDEN)
        try:
            OrderService.transition_order_status(
                order=order,
                new_status=Order.Status.CANCELLED,
                user=request.user,
                notes=request.data.get('reason', 'Cancelled via API')
            )
            return Response(OrderSerializer(order).data)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# --- RESTAURANT DASHBOARD APIS ---

class ApiRestaurantOrdersView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OrderSerializer(many=True)})
    def get(self, request):
        user = request.user
        if user.is_admin_role():
            orders = Order.objects.all().order_by('-created_at')[:30]
            return Response(OrderSerializer(orders, many=True).data)
        if not user.is_restaurant_staff():
            return Response({'error': 'Access restricted to restaurant staff.'}, status=status.HTTP_403_FORBIDDEN)
        restaurant_ids = user.restaurant_associations.filter(is_active=True).values_list('restaurant_id', flat=True)
        orders = Order.objects.filter(restaurant_id__in=restaurant_ids).order_by('-created_at')[:30]
        return Response(OrderSerializer(orders, many=True).data)


class ApiRestaurantOrderStatusView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: OrderSerializer})
    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        new_status = request.data.get('status')
        try:
            OrderService.transition_order_status(order=order, new_status=new_status, user=request.user)
            return Response(OrderSerializer(order).data)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


# --- DELIVERY APIS ---

class ApiDeliveryAssignmentsView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: DeliveryAssignmentSerializer(many=True)})
    def get(self, request):
        assignments = DeliveryAssignment.objects.filter(status=DeliveryAssignment.Status.UNASSIGNED)
        return Response(DeliveryAssignmentSerializer(assignments, many=True).data)


class ApiDeliveryAcceptView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: DeliveryAssignmentSerializer})
    def post(self, request, pk):
        try:
            assignment = DeliveryService.claim_assignment(pk, request.user)
            return Response(DeliveryAssignmentSerializer(assignment).data)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ApiDeliveryPickupView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: DeliveryAssignmentSerializer})
    def post(self, request, pk):
        assignment = get_object_or_404(DeliveryAssignment, pk=pk)
        try:
            DeliveryService.confirm_pickup(assignment, request.user)
            return Response(DeliveryAssignmentSerializer(assignment).data)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)


class ApiDeliveryCompleteView(views.APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: DeliveryAssignmentSerializer})
    def post(self, request, pk):
        assignment = get_object_or_404(DeliveryAssignment, pk=pk)
        try:
            DeliveryService.confirm_delivery(assignment, request.user, notes=request.data.get('notes', ''))
            return Response(DeliveryAssignmentSerializer(assignment).data)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
