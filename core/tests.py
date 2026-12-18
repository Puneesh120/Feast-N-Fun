from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.core.exceptions import ValidationError

from accounts.models import User, CustomerProfile, DeliveryPartnerProfile, SavedAddress
from restaurants.models import Restaurant, Cuisine
from menu.models import MenuCategory, MenuItem, MenuVariant, AddOnGroup, AddOn
from cart.models import Cart, CartItem
from cart.services import CartService
from orders.models import Order
from orders.services import OrderService
from promotions.models import Coupon
from payments.models import Payment
from payments.services import PaymentService
from delivery.models import DeliveryAssignment
from delivery.services import DeliveryService


class SavorlyCorePlatformTests(TestCase):
    def setUp(self):
        # 1. Setup Users
        self.customer = User.objects.create_user(
            username='test_alice',
            email='alice@test.com',
            password='password123',
            role=User.Role.CUSTOMER,
            first_name='Alice'
        )
        CustomerProfile.objects.create(user=self.customer)

        self.address = SavedAddress.objects.create(
            user=self.customer,
            label=SavedAddress.Label.HOME,
            recipient_name='Alice Test',
            phone_number='+1-555-0100',
            street_address='100 Elm Street',
            city='Metropolis',
            postal_code='10001',
            is_default=True
        )

        self.chef = User.objects.create_user(
            username='test_chef',
            email='chef@test.com',
            password='password123',
            role=User.Role.RESTAURANT_STAFF
        )

        self.courier = User.objects.create_user(
            username='test_courier',
            email='courier@test.com',
            password='password123',
            role=User.Role.DELIVERY_PARTNER
        )
        DeliveryPartnerProfile.objects.create(
            user=self.courier,
            vehicle_type=DeliveryPartnerProfile.VehicleType.SCOOTER,
            is_approved=True,
            is_available=True
        )

        # 2. Setup Restaurant & Menu
        self.cuisine = Cuisine.objects.create(name='Artisanal Pasta')
        self.restaurant = Restaurant.objects.create(
            name='Pasta Fresca',
            tagline='Fresh Handmade Pasta',
            street_address='12 Market St',
            city='Metropolis',
            postal_code='10001',
            minimum_order_amount=Decimal('15.00'),
            base_delivery_fee=Decimal('3.00'),
            packaging_fee=Decimal('1.00'),
            is_active=True,
            is_accepting_orders=True
        )
        self.restaurant.cuisines.add(self.cuisine)
        self.restaurant.staff_members.create(user=self.chef)

        self.category = MenuCategory.objects.create(
            restaurant=self.restaurant,
            name='Pastas',
            display_order=1
        )

        self.item = MenuItem.objects.create(
            restaurant=self.restaurant,
            category=self.category,
            name='Truffle Gnocchi',
            description='Soft potato gnocchi with fresh shaved truffles.',
            base_price=Decimal('20.00'),
            dietary_type=MenuItem.DietaryType.VEG,
            is_available=True
        )

        self.variant = MenuVariant.objects.create(
            item=self.item,
            name='Double Truffle',
            price_modifier=Decimal('5.00')
        )

        self.addon_group = AddOnGroup.objects.create(
            item=self.item,
            name='Additions',
            max_selections=2
        )
        self.addon = AddOn.objects.create(
            group=self.addon_group,
            name='Extra Parmigiano',
            price=Decimal('2.50')
        )

        # Second restaurant to test single-restaurant policy
        self.other_restaurant = Restaurant.objects.create(
            name='Sushi Lab',
            street_address='44 Tokyo Way',
            city='Metropolis',
            postal_code='10001',
            is_active=True,
            is_accepting_orders=True
        )
        self.other_cat = MenuCategory.objects.create(restaurant=self.other_restaurant, name='Rolls')
        self.other_item = MenuItem.objects.create(
            restaurant=self.other_restaurant,
            category=self.other_cat,
            name='Spicy Salmon Roll',
            description='Fresh salmon roll',
            base_price=Decimal('14.00')
        )

        # Coupon
        self.coupon = Coupon.objects.create(
            code='TEST20',
            title='20% Off Test',
            discount_type=Coupon.DiscountType.PERCENTAGE,
            discount_value=Decimal('20.00'),
            min_order_amount=Decimal('20.00'),
            max_discount_cap=Decimal('10.00'),
            valid_from=timezone.now() - timezone.timedelta(days=1),
            valid_until=timezone.now() + timezone.timedelta(days=30),
            is_active=True
        )

        self.client = Client()

    def test_cart_addition_and_pricing_calculation(self):
        """Test adding item with variant and addon, calculating totals with decimal accuracy"""
        cart = CartService.get_or_create_cart(user=self.customer)
        success, cart_item, err = CartService.add_to_cart(
            cart=cart,
            item_id=self.item.id,
            quantity=2,
            variant_id=self.variant.id,
            addon_ids=[self.addon.id]
        )
        self.assertTrue(success)
        # Unit price = base 20.00 + variant 5.00 + addon 2.50 = 27.50
        self.assertEqual(cart_item.unit_price, Decimal('27.50'))
        # Line total = 27.50 * 2 = 55.00
        self.assertEqual(cart_item.line_total, Decimal('55.00'))

        # Totals breakdown
        totals = CartService.calculate_totals(cart)
        self.assertEqual(totals['subtotal'], Decimal('55.00'))
        self.assertEqual(totals['packaging_charge'], Decimal('1.00'))
        # Subtotal 55.00 >= free delivery threshold ($45.00) -> delivery fee should be 0.00
        self.assertEqual(totals['delivery_fee'], Decimal('0.00'))
        # Tax = 5% of 55.00 = 2.75
        self.assertEqual(totals['tax_amount'], Decimal('2.75'))

    def test_single_restaurant_cart_policy(self):
        """Verify cart rejects mixing items from different restaurants"""
        cart = CartService.get_or_create_cart(user=self.customer)
        # Add item from Pasta Fresca
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1)
        self.assertEqual(cart.restaurant, self.restaurant)

        # Attempt to add item from Sushi Lab
        success, _, err = CartService.add_to_cart(cart=cart, item_id=self.other_item.id, quantity=1)
        self.assertFalse(success)
        self.assertIn("already contains items from 'Pasta Fresca'", err)

    def test_coupon_validation_and_discount(self):
        """Test coupon calculation with min order requirement"""
        cart = CartService.get_or_create_cart(user=self.customer)
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=2) # 2 * 20 = $40 subtotal
        cart.applied_coupon_code = 'TEST20'
        cart.save()

        totals = CartService.calculate_totals(cart)
        # 20% of 40 = $8.00 discount
        self.assertEqual(totals['discount_amount'], Decimal('8.00'))
        # Subtotal (40) + Packaging (1) + Delivery (3) + Tax (2) - Discount (8) = 38.00
        self.assertEqual(totals['final_total'], Decimal('38.00'))

    def test_end_to_end_order_lifecycle_fsm(self):
        """Test order creation, transitions through FSM, courier assignment, and payment"""
        cart = CartService.get_or_create_cart(user=self.customer)
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1) # Subtotal $20 >= Min order $15

        order = OrderService.create_order_from_cart(
            cart=cart,
            customer=self.customer,
            address_obj=self.address,
            payment_method=Payment.Method.MOCK_GATEWAY
        )

        self.assertEqual(order.status, Order.Status.PLACED)
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().item_name_snapshot, 'Truffle Gnocchi')
        self.assertIsNotNone(order.payment)
        self.assertIsNotNone(order.delivery_assignment)

        # Process Mock Online Payment
        PaymentService.process_mock_payment_success(order.payment)
        self.assertEqual(order.payment.status, Payment.Status.COMPLETED)

        # 1. Kitchen confirms order
        OrderService.transition_order_status(order, Order.Status.CONFIRMED, self.chef)
        self.assertEqual(order.status, Order.Status.CONFIRMED)

        # 2. Kitchen moves to preparing
        OrderService.transition_order_status(order, Order.Status.PREPARING, self.chef)
        self.assertEqual(order.status, Order.Status.PREPARING)

        # 3. Kitchen marks ready for courier
        OrderService.transition_order_status(order, Order.Status.READY_FOR_PICKUP, self.chef)
        self.assertEqual(order.status, Order.Status.READY_FOR_PICKUP)

        # 4. Courier claims assignment
        assignment = DeliveryService.claim_assignment(order.delivery_assignment.id, self.courier)
        self.assertEqual(assignment.partner, self.courier)
        self.assertEqual(assignment.status, DeliveryAssignment.Status.ACCEPTED)

        # 5. Courier confirms pickup
        DeliveryService.confirm_pickup(assignment, self.courier)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.OUT_FOR_DELIVERY)

        # 6. Courier completes delivery
        DeliveryService.confirm_delivery(assignment, self.courier, notes="Handed to Alice")
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.DELIVERED)
        self.assertIsNotNone(order.actual_delivery_time)

    def test_rest_api_discovery_endpoints(self):
        """Test API v1 endpoints for restaurants and menu"""
        resp = self.client.get(reverse('api_restaurants'))
        self.assertEqual(resp.status_code, 200)

        resp_detail = self.client.get(reverse('api_restaurant_detail', kwargs={'pk': self.restaurant.id}))
        self.assertEqual(resp_detail.status_code, 200)
        self.assertEqual(resp_detail.data['name'], 'Pasta Fresca')

        resp_menu = self.client.get(reverse('api_restaurant_menu', kwargs={'pk': self.restaurant.id}))
        self.assertEqual(resp_menu.status_code, 200)
        self.assertTrue(len(resp_menu.data) > 0)

    def test_checkout_requires_payment_method_and_shows_online_gateway(self):
        """Checkout keeps cart safe until payment verified via Swiggy/Zomato payment sheet, and refunds on cancel"""
        self.client.force_login(self.customer)
        cart = CartService.get_or_create_cart(user=self.customer)
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1)

        # 1. GET checkout renders explicit Pay Online vs Cash on Delivery options with neither pre-checked
        resp_get = self.client.get(reverse('checkout'))
        self.assertEqual(resp_get.status_code, 200)
        self.assertContains(resp_get, 'Pay Online')
        self.assertContains(resp_get, 'Cash on Delivery')
        self.assertNotContains(resp_get, 'value="MOCK_GATEWAY" checked')

        # 2. POST without payment_method should NOT place an order
        resp_missing = self.client.post(reverse('checkout'), {'address_id': self.address.id})
        self.assertEqual(resp_missing.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)

        # 3. POST with Online (MOCK_GATEWAY) redirects to /checkout/payment/ and keeps Cart intact (0 orders yet!)
        resp_online = self.client.post(reverse('checkout'), {
            'address_id': self.address.id,
            'payment_method': Payment.Method.MOCK_GATEWAY,
        })
        self.assertRedirects(resp_online, reverse('checkout_payment'))
        self.assertEqual(Order.objects.count(), 0)
        self.assertTrue(cart.items.exists())

        # GET payment sheet shows UPI QR, Cards, Wallets, NetBanking, Pay Later, and COD
        resp_sheet = self.client.get(reverse('checkout_payment'))
        self.assertEqual(resp_sheet.status_code, 200)
        self.assertContains(resp_sheet, 'aria-label="UPI Payment QR Code"')
        self.assertContains(resp_sheet, 'Credit &amp; Debit Cards')
        self.assertContains(resp_sheet, 'Wallets')
        self.assertContains(resp_sheet, 'NetBanking')
        self.assertContains(resp_sheet, 'Pay Later')

        # 4. Initiating UPI QR Scan shows large QR screen and STILL keeps 0 orders & cart intact
        resp_upi_qr = self.client.post(reverse('checkout_payment'), {
            'action': 'start_upi_qr',
            'upi_app': 'Google Pay',
        })
        self.assertEqual(resp_upi_qr.status_code, 302)
        self.assertIn('step=upi_qr', resp_upi_qr.url)
        self.assertEqual(Order.objects.count(), 0)

        resp_qr_screen = self.client.get(resp_upi_qr.url)
        self.assertEqual(resp_qr_screen.status_code, 200)
        self.assertContains(resp_qr_screen, 'Scan QR with Google Pay')
        self.assertContains(resp_qr_screen, 'aria-label="UPI Payment QR Code"')
        self.assertNotContains(resp_qr_screen, 'I Have Scanned')
        self.assertContains(resp_qr_screen, 'Waiting for UPI scan...')

        # 5. Simulate failure preserves cart; then auto-verify UPI QR settles order automatically
        resp_fail = self.client.post(reverse('checkout_payment'), {
            'action': 'simulate_failure',
        })
        self.assertEqual(resp_fail.status_code, 200)
        self.assertEqual(Order.objects.count(), 0)
        self.assertTrue(cart.items.exists())

        resp_auto = self.client.post(reverse('checkout_payment_auto_verify'))
        self.assertEqual(resp_auto.status_code, 200)
        auto_json = resp_auto.json()
        self.assertTrue(auto_json['success'])
        self.assertEqual(auto_json['status'], Payment.Status.COMPLETED)
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(auto_json['redirect_url'], reverse('order_tracking', kwargs={'order_id': order.id}))
        self.assertEqual(order.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(order.payment.payment_method, Payment.Method.UPI)
        self.assertFalse(cart.items.exists())

        # 6. Cancelling a settled online order triggers automatic refund
        OrderService.transition_order_status(order, Order.Status.CANCELLED, self.customer, notes="Changed mind")
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.status, Payment.Status.REFUNDED)
        self.assertEqual(order.payment.refunds.count(), 1)

    def test_checkout_cod_and_order_payment_switch_to_cod(self):
        """Test Cash on Delivery (no QR), Card 3DS OTP, and switching a pending order to COD"""
        self.client.force_login(self.customer)
        cart = CartService.get_or_create_cart(user=self.customer)
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1)

        # 1. Checkout directly with COD — must NOT show QR code or QR copy
        resp_cod = self.client.post(reverse('checkout'), {
            'address_id': self.address.id,
            'payment_method': Payment.Method.COD,
        })
        order_cod = Order.objects.first()
        self.assertRedirects(resp_cod, reverse('order_tracking', kwargs={'order_id': order_cod.id}))
        self.assertEqual(order_cod.payment.payment_method, Payment.Method.COD)
        self.assertEqual(order_cod.payment.status, Payment.Status.PENDING)
        resp_track_cod = self.client.get(reverse('order_tracking', kwargs={'order_id': order_cod.id}))
        self.assertNotContains(resp_track_cod, 'aria-label="UPI Payment QR Code"')
        self.assertNotContains(resp_track_cod, 'UPI QR')

        # 2. Card 3DS OTP flow via /checkout/payment/
        cart.refresh_from_db()
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1)
        self.client.post(reverse('checkout'), {
            'address_id': self.address.id,
            'payment_method': Payment.Method.MOCK_GATEWAY,
        })
        resp_card = self.client.post(reverse('checkout_payment'), {
            'action': 'start_card_otp',
            'card_number': '4242 4242 4242 4242',
            'card_expiry': '12/29',
            'card_cvv': '123',
        })
        self.assertEqual(resp_card.status_code, 302)
        self.assertIn('step=card_otp', resp_card.url)
        self.assertEqual(Order.objects.count(), 1)  # Still not placed before OTP!

        resp_otp = self.client.post(reverse('checkout_payment'), {
            'action': 'confirm_card_otp',
            'otp_code': '123456',
        })
        self.assertEqual(Order.objects.count(), 2)
        order_card = Order.objects.exclude(id=order_cod.id).first()
        self.assertRedirects(resp_otp, reverse('order_tracking', kwargs={'order_id': order_card.id}))
        self.assertEqual(order_card.payment.payment_method, Payment.Method.CARD)
        self.assertEqual(order_card.payment.status, Payment.Status.COMPLETED)
        self.assertEqual(order_card.payment.instrument_detail, 'Visa •••• 4242')

        # 3. Legacy /orders/<id>/pay/ switching a pending online order to COD
        cart.refresh_from_db()
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1)
        order_pending = OrderService.create_order_from_cart(
            cart=cart,
            customer=self.customer,
            address_obj=self.address,
            payment_method=Payment.Method.MOCK_GATEWAY,
        )
        resp_switch = self.client.post(reverse('payment_checkout', kwargs={'order_id': order_pending.id}), {
            'action': 'switch_to_cod',
        })
        self.assertRedirects(resp_switch, reverse('order_tracking', kwargs={'order_id': order_pending.id}))
        order_pending.payment.refresh_from_db()
        self.assertEqual(order_pending.payment.payment_method, Payment.Method.COD)
        self.assertEqual(order_pending.payment.status, Payment.Status.PENDING)

    def test_live_bike_navigation_tracking_phases(self):
        """Verify order tracking map & api_order_status show captain riding towards restaurant then towards customer"""
        self.client.force_login(self.customer)
        cart = CartService.get_or_create_cart(user=self.customer)
        CartService.add_to_cart(cart=cart, item_id=self.item.id, quantity=1)
        order = OrderService.create_order_from_cart(
            cart=cart,
            customer=self.customer,
            address_obj=self.address,
            payment_method=Payment.Method.COD,
        )

        # Phase 1: Before captain claims order -> SEARCHING_CAPTAIN
        resp1 = self.client.get(reverse('api_order_status', kwargs={'order_id': order.id}))
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(resp1.json()['nav_phase'], 'SEARCHING_CAPTAIN')

        # Phase 2: Captain claims order -> CAPTAIN_TO_RESTAURANT ("riding towards")
        assignment = DeliveryService.claim_assignment(order.delivery_assignment.id, self.courier)
        resp2 = self.client.get(reverse('api_order_status', kwargs={'order_id': order.id}))
        data2 = resp2.json()
        self.assertEqual(data2['nav_phase'], 'CAPTAIN_TO_RESTAURANT')
        self.assertTrue(data2['has_partner'])
        self.assertIn('riding towards', data2['nav_headline'])

        track_page = self.client.get(reverse('order_tracking', kwargs={'order_id': order.id}))
        self.assertContains(track_page, 'Live Delivery Captain Navigation Map')
        self.assertContains(track_page, 'Riding to Restaurant')

        # Phase 3: Captain picks up food -> CAPTAIN_TO_CUSTOMER ("riding towards you!")
        OrderService.transition_order_status(order, Order.Status.CONFIRMED, self.chef)
        OrderService.transition_order_status(order, Order.Status.PREPARING, self.chef)
        OrderService.transition_order_status(order, Order.Status.READY_FOR_PICKUP, self.chef)
        DeliveryService.confirm_pickup(assignment, self.courier)
        resp3 = self.client.get(reverse('api_order_status', kwargs={'order_id': order.id}))
        data3 = resp3.json()
        self.assertEqual(data3['nav_phase'], 'CAPTAIN_TO_CUSTOMER')
        self.assertIn('riding towards you', data3['nav_headline'])

        # Phase 4: Delivered -> DELIVERED & COD automatically settled
        DeliveryService.confirm_delivery(assignment, self.courier)
        resp4 = self.client.get(reverse('api_order_status', kwargs={'order_id': order.id}))
        self.assertEqual(resp4.json()['nav_phase'], 'DELIVERED')
        order.payment.refresh_from_db()
        self.assertEqual(order.payment.status, Payment.Status.COMPLETED)

    def test_strict_section_filtering_and_rolling_dishes(self):
        """Ensure Pure Veg / Non-Veg sections strictly isolate dishes with zero mismatch and show rolling strips"""
        # Add a NON_VEG dish to self.restaurant so it becomes a mixed kitchen, and add a pure veg kitchen
        MenuItem.objects.create(
            restaurant=self.restaurant,
            category=self.category,
            name='Spicy Chicken Penne',
            description='Grilled chicken pasta',
            base_price=Decimal('240.00'),
            dietary_type=MenuItem.DietaryType.NON_VEG,
            is_available=True,
        )
        pure_veg_rest = Restaurant.objects.create(
            name='Pure Veg Tiffin',
            street_address='5 Gandhi Bazaar',
            city='Bengaluru',
            postal_code='560004',
            is_active=True,
            is_accepting_orders=True,
        )
        pv_cat = MenuCategory.objects.create(restaurant=pure_veg_rest, name='Dosas')
        MenuItem.objects.create(
            restaurant=pure_veg_rest,
            category=pv_cat,
            name='Benne Masala Dosa',
            description='Crispy butter dosa',
            base_price=Decimal('90.00'),
            dietary_type=MenuItem.DietaryType.VEG,
            is_available=True,
        )

        # 1. All kitchens page displays rolling dish strips for every kitchen
        resp_all = self.client.get(reverse('restaurant_list'))
        self.assertEqual(resp_all.status_code, 200)
        self.assertContains(resp_all, 'restaurant-dishes-roller')
        self.assertContains(resp_all, 'Pasta Fresca')
        self.assertContains(resp_all, 'Pure Veg Tiffin')

        # 2. Pure Veg section strictly shows ONLY 100% Pure Veg kitchens & ZERO Non-Veg dishes
        resp_veg = self.client.get(reverse('restaurant_list') + '?dietary=VEG')
        self.assertEqual(resp_veg.status_code, 200)
        self.assertContains(resp_veg, 'Pure Veg Tiffin')
        self.assertContains(resp_veg, 'Benne Masala Dosa')
        self.assertNotContains(resp_veg, 'Pasta Fresca')
        self.assertNotContains(resp_veg, 'Spicy Chicken Penne')

        # 3. Non-Veg section strictly shows ONLY Non-Veg dishes in rolling strips
        resp_nv = self.client.get(reverse('restaurant_list') + '?dietary=NON_VEG')
        self.assertEqual(resp_nv.status_code, 200)
        self.assertContains(resp_nv, 'Pasta Fresca')
        self.assertContains(resp_nv, 'Spicy Chicken Penne')
        self.assertNotContains(resp_nv, 'Truffle Gnocchi')
        self.assertNotContains(resp_nv, 'Pure Veg Tiffin')

        # 4. Restaurant detail strictly enforces ?dietary=VEG / ?dietary=NON_VEG on server
        detail_veg = self.client.get(reverse('restaurant_detail', kwargs={'slug': self.restaurant.slug}) + '?dietary=VEG')
        self.assertEqual(detail_veg.status_code, 200)
        self.assertContains(detail_veg, 'Truffle Gnocchi')
        self.assertNotContains(detail_veg, 'Spicy Chicken Penne')

        detail_nv = self.client.get(reverse('restaurant_detail', kwargs={'slug': self.restaurant.slug}) + '?dietary=NON_VEG')
        self.assertEqual(detail_nv.status_code, 200)
        self.assertContains(detail_nv, 'Spicy Chicken Penne')
        self.assertNotContains(detail_nv, 'Truffle Gnocchi')
