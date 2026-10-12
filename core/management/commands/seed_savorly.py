import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth import get_user_model

from accounts.models import CustomerProfile, DeliveryPartnerProfile, SavedAddress
from restaurants.models import Cuisine, Restaurant, RestaurantHours, RestaurantStaff
from menu.models import MenuCategory, MenuItem, MenuVariant, AddOnGroup, AddOn
from discovery.models import FoodCollection
from promotions.models import Coupon
from orders.models import Order, OrderItem, OrderItemAddOn, OrderStatusHistory
from payments.models import Payment
from delivery.models import DeliveryAssignment
from reviews.models import Review, FavoriteRestaurant

User = get_user_model()


class Command(BaseCommand):
    help = "Populates Savorly with high-fidelity restaurants, menus, dishes, collections, and demo accounts."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Savorly platform database..."))

        # 1. Accounts & Roles
        admin, _ = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@savorly.internal',
                'first_name': 'Eleanor',
                'last_name': 'Vance',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            }
        )
        admin.set_password('admin123')
        admin.save()

        # Customer Alice
        alice, _ = User.objects.get_or_create(
            username='customer_alice',
            defaults={
                'email': 'alice@example.com',
                'first_name': 'Alice',
                'last_name': 'Kingsley',
                'role': User.Role.CUSTOMER,
                'phone_number': '+1-555-0192',
            }
        )
        alice.set_password('customer123')
        alice.save()
        CustomerProfile.objects.get_or_create(
            user=alice,
            defaults={'dietary_preferences': 'Vegetarian, Organic'}
        )

        # Alice's Saved Addresses
        alice_home, _ = SavedAddress.objects.get_or_create(
            user=alice,
            label=SavedAddress.Label.HOME,
            defaults={
                'recipient_name': 'Alice Kingsley',
                'phone_number': '+1-555-0192',
                'street_address': '742 Evergreen Terrace, Apt 4B',
                'landmark': 'Near Botanical Gardens',
                'city': 'Metropolis',
                'state': 'NY',
                'postal_code': '10001',
                'delivery_instructions': 'Ring buzzer 4B. Leave at door if no answer.',
                'is_default': True,
            }
        )

        SavedAddress.objects.get_or_create(
            user=alice,
            label=SavedAddress.Label.WORK,
            defaults={
                'recipient_name': 'Alice Kingsley (Office)',
                'phone_number': '+1-555-0192',
                'street_address': '100 Lexington Ave, 14th Floor',
                'landmark': 'Savorly Innovation Labs',
                'city': 'Metropolis',
                'state': 'NY',
                'postal_code': '10016',
                'delivery_instructions': 'Deliver to reception on 14th floor.',
                'is_default': False,
            }
        )

        # Customer Bob
        bob, _ = User.objects.get_or_create(
            username='customer_bob',
            defaults={
                'email': 'bob@example.com',
                'first_name': 'Bob',
                'last_name': 'Holloway',
                'role': User.Role.CUSTOMER,
                'phone_number': '+1-555-0188',
            }
        )
        bob.set_password('customer123')
        bob.save()
        CustomerProfile.objects.get_or_create(
            user=bob,
            defaults={'dietary_preferences': 'High-Protein, Casual'}
        )

        # Delivery Partner Sam
        sam, _ = User.objects.get_or_create(
            username='courier_sam',
            defaults={
                'email': 'sam.courier@savorly.internal',
                'first_name': 'Sam',
                'last_name': 'Porter',
                'role': User.Role.DELIVERY_PARTNER,
                'phone_number': '+1-555-0771',
            }
        )
        sam.set_password('courier123')
        sam.save()
        DeliveryPartnerProfile.objects.get_or_create(
            user=sam,
            defaults={
                'vehicle_type': DeliveryPartnerProfile.VehicleType.SCOOTER,
                'vehicle_number': 'E-SCOOT-882',
                'license_number': 'DL-NY-9021',
                'is_approved': True,
                'is_available': True,
                'total_deliveries': 142,
                'rating': Decimal('4.95'),
            }
        )

        # Delivery Partner Maya
        maya, _ = User.objects.get_or_create(
            username='courier_maya',
            defaults={
                'email': 'maya.courier@savorly.internal',
                'first_name': 'Maya',
                'last_name': 'Lin',
                'role': User.Role.DELIVERY_PARTNER,
                'phone_number': '+1-555-0779',
            }
        )
        maya.set_password('courier123')
        maya.save()
        DeliveryPartnerProfile.objects.get_or_create(
            user=maya,
            defaults={
                'vehicle_type': DeliveryPartnerProfile.VehicleType.BICYCLE,
                'vehicle_number': 'BIKE-303',
                'license_number': 'DL-NY-4488',
                'is_approved': True,
                'is_available': True,
                'total_deliveries': 89,
                'rating': Decimal('4.90'),
            }
        )

        # Restaurant Staff Marco
        chef_marco, _ = User.objects.get_or_create(
            username='chef_marco',
            defaults={
                'email': 'marco@truffletable.internal',
                'first_name': 'Marco',
                'last_name': 'Bellini',
                'role': User.Role.RESTAURANT_STAFF,
                'phone_number': '+1-555-0331',
            }
        )
        chef_marco.set_password('restaurant123')
        chef_marco.save()

        # Restaurant Staff Elena
        chef_elena, _ = User.objects.get_or_create(
            username='chef_elena',
            defaults={
                'email': 'elena@verdanthearth.internal',
                'first_name': 'Elena',
                'last_name': 'Rostova',
                'role': User.Role.RESTAURANT_STAFF,
                'phone_number': '+1-555-0335',
            }
        )
        chef_elena.set_password('restaurant123')
        chef_elena.save()

        # 2. Cuisines
        cuisines_data = [
            ("Italian & Handmade Pasta", "Authentic slow-rolled pastas, artisanal truffles, and wood-fired focaccia."),
            ("Farm-to-Table & Botanical", "Locally sourced seasonal vegetables, organic heritage grains, and garden herbs."),
            ("Artisanal Ramen & Broths", "18-hour simmered broths, handmade springy noodles, and braised chashu."),
            ("Coastal Spice & Curry", "Tantalizing coastal curries, fresh ocean catch, and fragrant aromatic rice."),
            ("Artisan Bakery & Pastries", "Slow-fermented sourdoughs, laminated croissants, and specialty pour-overs."),
            ("Clean Greens & Nourish Bowls", "Vibrant macro-balanced bowls, microgreens, and cold-pressed botanical tonics."),
        ]
        created_cuisines = {}
        for c_name, c_desc in cuisines_data:
            c_obj, _ = Cuisine.objects.get_or_create(name=c_name, defaults={'description': c_desc})
            created_cuisines[c_name] = c_obj

        # 3. Restaurants
        restaurants_data = [
            {
                'name': 'The Truffle Table',
                'tagline': 'Hand-rolled heritage pasta and seasonal black truffles.',
                'description': 'Rooted in Piedmontese culinary traditions, The Truffle Table celebrates handmade egg-yolk pastas, wild mushrooms, and fragrant black winter truffles imported weekly.',
                'street_address': '482 Mercer Street',
                'city': 'Metropolis',
                'postal_code': '10012',
                'price_tier': Restaurant.PriceTier.PREMIUM,
                'estimated_delivery_min': 25,
                'estimated_delivery_max': 38,
                'minimum_order_amount': Decimal('20.00'),
                'base_delivery_fee': Decimal('3.50'),
                'packaging_fee': Decimal('1.50'),
                'average_rating': Decimal('4.92'),
                'total_reviews': 324,
                'is_featured': True,
                'staff': [(chef_marco, RestaurantStaff.Role.OWNER)],
                'cuisines': [created_cuisines['Italian & Handmade Pasta']],
            },
            {
                'name': 'Verdant Hearth Bistro',
                'tagline': 'Living soil produce cooked over slow fruitwood embers.',
                'description': 'A celebration of biodynamic farms, heirloom grains, and fire-roasted botanicals. Each dish mirrors the micro-season of upstate family growers.',
                'street_address': '124 Hudson Way',
                'city': 'Metropolis',
                'postal_code': '10013',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'estimated_delivery_min': 20,
                'estimated_delivery_max': 32,
                'minimum_order_amount': Decimal('15.00'),
                'base_delivery_fee': Decimal('2.99'),
                'packaging_fee': Decimal('1.00'),
                'average_rating': Decimal('4.88'),
                'total_reviews': 210,
                'is_featured': True,
                'staff': [(chef_elena, RestaurantStaff.Role.MANAGER)],
                'cuisines': [created_cuisines['Farm-to-Table & Botanical']],
            },
            {
                'name': 'Kurogane Ramen Lab',
                'tagline': 'Kyoto-style tori paitan and 72-hour aged wheat noodles.',
                'description': 'Obsessively engineered ramen broths emulsified with collagen and pure marrow, accompanied by melt-in-your-mouth Kurobuta pork and marinated ramen eggs.',
                'street_address': '318 St. Marks Place',
                'city': 'Metropolis',
                'postal_code': '10003',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'estimated_delivery_min': 20,
                'estimated_delivery_max': 30,
                'minimum_order_amount': Decimal('16.00'),
                'base_delivery_fee': Decimal('2.50'),
                'packaging_fee': Decimal('1.25'),
                'average_rating': Decimal('4.90'),
                'total_reviews': 450,
                'is_featured': True,
                'staff': [],
                'cuisines': [created_cuisines['Artisanal Ramen & Broths']],
            },
            {
                'name': 'Silk & Tamarind Coastal Kitchen',
                'tagline': 'Sun-dried spices, roasted coconut, and fresh bay catch.',
                'description': 'Vibrant coastal dishes hailing from Kerala, Goa, and Sri Lanka. Layered aromatics, hand-ground masalas, and warm flaky Malabar parottas.',
                'street_address': '88 Christopher Street',
                'city': 'Metropolis',
                'postal_code': '10014',
                'price_tier': Restaurant.PriceTier.PREMIUM,
                'estimated_delivery_min': 30,
                'estimated_delivery_max': 45,
                'minimum_order_amount': Decimal('22.00'),
                'base_delivery_fee': Decimal('3.99'),
                'packaging_fee': Decimal('1.50'),
                'average_rating': Decimal('4.85'),
                'total_reviews': 188,
                'is_featured': False,
                'staff': [],
                'cuisines': [created_cuisines['Coastal Spice & Curry']],
            },
            {
                'name': 'Morningside Sourdough & Café',
                'tagline': 'Naturally leavened loaves, golden croissants, and single-origin brews.',
                'description': 'Wild yeast fermented for 48 hours, stone-ground flours, and cultured French Normandy butter.',
                'street_address': '54 Amsterdam Avenue',
                'city': 'Metropolis',
                'postal_code': '10023',
                'price_tier': Restaurant.PriceTier.AFFORDABLE,
                'estimated_delivery_min': 15,
                'estimated_delivery_max': 25,
                'minimum_order_amount': Decimal('12.00'),
                'base_delivery_fee': Decimal('1.99'),
                'packaging_fee': Decimal('0.75'),
                'average_rating': Decimal('4.94'),
                'total_reviews': 512,
                'is_featured': True,
                'staff': [],
                'cuisines': [created_cuisines['Artisan Bakery & Pastries']],
            },
            {
                'name': 'Sunlit Botanical Bowls',
                'tagline': 'Macro-nutrient tuned superfood bowls, dressings, and cold elixirs.',
                'description': 'Clean, vibrant, energizing meals built on sprouted ancient grains, marinated organic tofu, avocado rose, and homemade fermented kimchis.',
                'street_address': '201 Spring Street',
                'city': 'Metropolis',
                'postal_code': '10012',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'estimated_delivery_min': 18,
                'estimated_delivery_max': 28,
                'minimum_order_amount': Decimal('14.00'),
                'base_delivery_fee': Decimal('2.49'),
                'packaging_fee': Decimal('1.00'),
                'average_rating': Decimal('4.79'),
                'total_reviews': 175,
                'is_featured': False,
                'staff': [],
                'cuisines': [created_cuisines['Clean Greens & Nourish Bowls']],
            },
        ]

        created_restaurants = {}
        for r_info in restaurants_data:
            rest, _ = Restaurant.objects.get_or_create(
                name=r_info['name'],
                defaults={
                    'tagline': r_info['tagline'],
                    'description': r_info['description'],
                    'street_address': r_info['street_address'],
                    'city': r_info['city'],
                    'postal_code': r_info['postal_code'],
                    'price_tier': r_info['price_tier'],
                    'estimated_delivery_min': r_info['estimated_delivery_min'],
                    'estimated_delivery_max': r_info['estimated_delivery_max'],
                    'minimum_order_amount': r_info['minimum_order_amount'],
                    'base_delivery_fee': r_info['base_delivery_fee'],
                    'packaging_fee': r_info['packaging_fee'],
                    'average_rating': r_info['average_rating'],
                    'total_reviews': r_info['total_reviews'],
                    'is_featured': r_info['is_featured'],
                    'is_active': True,
                    'is_accepting_orders': True,
                }
            )
            for c_obj in r_info['cuisines']:
                rest.cuisines.add(c_obj)
            for staff_u, s_role in r_info['staff']:
                RestaurantStaff.objects.get_or_create(
                    restaurant=rest,
                    user=staff_u,
                    defaults={'role': s_role, 'is_active': True}
                )
            # Create standard opening hours (7 days, 10:00 to 23:00)
            for day in range(7):
                RestaurantHours.objects.get_or_create(
                    restaurant=rest,
                    day_of_week=day,
                    defaults={
                        'opening_time': datetime.time(9, 30),
                        'closing_time': datetime.time(22, 30),
                        'is_closed': False,
                    }
                )
            created_restaurants[r_info['name']] = rest

        # 4. Detailed Menus for Restaurants
        # A) The Truffle Table Menu
        tt = created_restaurants['The Truffle Table']
        cat_handmade_pasta, _ = MenuCategory.objects.get_or_create(
            restaurant=tt, name="Handmade Pastas", defaults={'display_order': 1}
        )
        cat_antipasti, _ = MenuCategory.objects.get_or_create(
            restaurant=tt, name="Antipasti & Starters", defaults={'display_order': 2}
        )
        cat_dolci, _ = MenuCategory.objects.get_or_create(
            restaurant=tt, name="Dolci & Beverages", defaults={'display_order': 3}
        )

        # Dishes for Truffle Table
        dish_tagliolini, _ = MenuItem.objects.get_or_create(
            restaurant=tt,
            category=cat_handmade_pasta,
            name="Tajarin al Tartufo Nero",
            defaults={
                'description': "40-egg-yolk thin tagliolini pasta tossed in mountain cultured butter, Parmigiano-Reggiano Vacche Rosse, and freshly shaved Norcia black truffles.",
                'base_price': Decimal('24.50'),
                'preparation_time_minutes': 16,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 580,
            }
        )
        # Variants
        MenuVariant.objects.get_or_create(item=dish_tagliolini, name="Standard Portion", defaults={'price_modifier': Decimal('0.00'), 'is_default': True})
        MenuVariant.objects.get_or_create(item=dish_tagliolini, name="Double Truffle Shaving", defaults={'price_modifier': Decimal('9.00')})

        # Add-ons
        grp_bread, _ = AddOnGroup.objects.get_or_create(item=dish_tagliolini, name="Accompaniments", defaults={'max_selections': 2})
        AddOn.objects.get_or_create(group=grp_bread, name="Warm Rosemary Focaccia with Sea Salt", defaults={'price': Decimal('3.50')})
        AddOn.objects.get_or_create(group=grp_bread, name="Extra 24-Month Parmigiano Reggiano", defaults={'price': Decimal('2.00')})

        dish_burrata, _ = MenuItem.objects.get_or_create(
            restaurant=tt,
            category=cat_antipasti,
            name="Pugliese Burrata & Charred Figs",
            defaults={
                'description': "Creamy Puglia burrata with caramelized Mission figs, aged balsamic drizzle, wild baby arugula, and toasted hazelnuts.",
                'base_price': Decimal('16.00'),
                'preparation_time_minutes': 10,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'is_gluten_free': True,
                'calories': 420,
            }
        )

        dish_tiramisu, _ = MenuItem.objects.get_or_create(
            restaurant=tt,
            category=cat_dolci,
            name="Classico Espresso Tiramisu",
            defaults={
                'description': "House-baked savoiardi dipped in Roman espresso and dark marsala, layered with whipped mascarpone cream and Valrhona cocoa.",
                'base_price': Decimal('10.50'),
                'preparation_time_minutes': 5,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'calories': 390,
            }
        )

        # B) Kurogane Ramen Lab Menu
        kuro = created_restaurants['Kurogane Ramen Lab']
        cat_ramen, _ = MenuCategory.objects.get_or_create(restaurant=kuro, name="Artisanal Ramen", defaults={'display_order': 1})
        cat_izakaya, _ = MenuCategory.objects.get_or_create(restaurant=kuro, name="Izakaya Bites", defaults={'display_order': 2})

        dish_tori, _ = MenuItem.objects.get_or_create(
            restaurant=kuro,
            category=cat_ramen,
            name="Signature Tori Paitan Ramen",
            defaults={
                'description': "Rich, velvety chicken marrow broth, slow-cooked pork chashu, menma bamboo shoots, scallions, and black garlic oil drizzle.",
                'base_price': Decimal('18.50'),
                'preparation_time_minutes': 14,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 710,
            }
        )
        MenuVariant.objects.get_or_create(item=dish_tori, name="Regular Noodle Firmness", defaults={'price_modifier': Decimal('0.00'), 'is_default': True})
        MenuVariant.objects.get_or_create(item=dish_tori, name="Katame (Extra Firm Noodles)", defaults={'price_modifier': Decimal('0.00')})
        MenuVariant.objects.get_or_create(item=dish_tori, name="Large Kaedama (Extra Noodles)", defaults={'price_modifier': Decimal('3.00')})

        grp_ramen_toppings, _ = AddOnGroup.objects.get_or_create(item=dish_tori, name="Custom Ramen Toppings", defaults={'max_selections': 3})
        AddOn.objects.get_or_create(group=grp_ramen_toppings, name="Ajitsuke Tamago (Marinated Soft Egg)", defaults={'price': Decimal('2.00')})
        AddOn.objects.get_or_create(group=grp_ramen_toppings, name="Torched Pork Chashu (2 slices)", defaults={'price': Decimal('4.00')})
        AddOn.objects.get_or_create(group=grp_ramen_toppings, name="Roasted Seaweed Nori (3 sheets)", defaults={'price': Decimal('1.50')})

        dish_gyoza, _ = MenuItem.objects.get_or_create(
            restaurant=kuro,
            category=cat_izakaya,
            name="Crispy Kurobuta Pork Gyoza (6 pcs)",
            defaults={
                'description': "Pan-seared dumplings with lace skirt, filled with seasoned minced Berkshire pork, cabbage, and scallions. Served with citrus ponzu dip.",
                'base_price': Decimal('9.50'),
                'preparation_time_minutes': 10,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'is_featured': False,
                'calories': 340,
            }
        )

        # C) Verdant Hearth Bistro Menu
        vh = created_restaurants['Verdant Hearth Bistro']
        cat_vh_mains, _ = MenuCategory.objects.get_or_create(restaurant=vh, name="Hearth Mains", defaults={'display_order': 1})
        dish_mushroom_risotto, _ = MenuItem.objects.get_or_create(
            restaurant=vh,
            category=cat_vh_mains,
            name="Wild Chanterelle & Farro Risotto",
            defaults={
                'description': "Creamy heirloom farro slow-simmered with foraged chanterelles, black garlic thyme broth, and toasted hazelnut pangrattato.",
                'base_price': Decimal('21.00'),
                'preparation_time_minutes': 18,
                'dietary_type': MenuItem.DietaryType.VEGAN,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 480,
            }
        )

        # D) Morningside Sourdough & Café
        ms = created_restaurants['Morningside Sourdough & Café']
        cat_pastry, _ = MenuCategory.objects.get_or_create(restaurant=ms, name="Artisan Pastries & Loaves", defaults={'display_order': 1})
        dish_croissant, _ = MenuItem.objects.get_or_create(
            restaurant=ms,
            category=cat_pastry,
            name="Twice-Baked Almond Croissant",
            defaults={
                'description': "Laminated with cultured Normandy butter, infused with vanilla bean syrup, and filled with rich almond frangipane cream.",
                'base_price': Decimal('6.50'),
                'preparation_time_minutes': 5,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'calories': 410,
            }
        )

        # 5. Curated Collections
        colls = [
            ("Comfort Food Favorites", "comfort-food-favorites", "Dishes that feel like a warm hug on any day of the week.", "Comfort", [tt, kuro]),
            ("Fresh and Feel-Good", "fresh-and-feel-good", "Clean, nutrient-dense ingredients sourced straight from ethical growers.", "Vitality", [vh, created_restaurants['Sunlit Botanical Bowls']]),
            ("Under 30 Minutes", "under-30-minutes", "Expedited kitchen prep for when hunger cannot wait.", "Fast Prep", [ms, kuro]),
            ("Local Gems", "local-gems", "Neighborhood culinary secrets adored by discerning residents.", "Local", [tt, vh, created_restaurants['Silk & Tamarind Coastal Kitchen']]),
            ("Weekend Indulgence", "weekend-indulgence", "Multi-course feasts, artisanal truffles, and decadent pastries.", "Indulge", [tt, ms]),
            ("Chef's Picks", "chefs-picks", "Standout dishes hand-selected by executive culinary leaders.", "Curated", [tt, vh, kuro]),
            ("Late-Night Cravings", "late-night-cravings", "Midnight ramen, piping broth, and savory bites delivered past dark.", "Late Night", [kuro]),
        ]
        for c_title, c_slug, c_sub, c_badge, r_list in colls:
            col_obj, _ = FoodCollection.objects.get_or_create(
                slug=c_slug,
                defaults={
                    'title': c_title,
                    'subtitle': c_sub,
                    'badge_label': c_badge,
                    'is_active': True,
                }
            )
            col_obj.restaurants.set(r_list)

        # 6. Promotional Coupons
        coupons_data = [
            ("SAVOR20", "20% Off Your Culinary Discovery", Coupon.DiscountType.PERCENTAGE, Decimal('20.00'), Decimal('25.00'), Decimal('10.00')),
            ("FIRSTBITE", "$5 Off Welcome Offer", Coupon.DiscountType.FIXED, Decimal('5.00'), Decimal('20.00'), None),
            ("WEEKEND15", "15% Off Weekend Indulgence", Coupon.DiscountType.PERCENTAGE, Decimal('15.00'), Decimal('30.00'), Decimal('8.00')),
        ]
        for code, title, dtype, dval, min_ord, cap in coupons_data:
            Coupon.objects.get_or_create(
                code=code,
                defaults={
                    'title': title,
                    'discount_type': dtype,
                    'discount_value': dval,
                    'min_order_amount': min_ord,
                    'max_discount_cap': cap,
                    'valid_from': timezone.now() - datetime.timedelta(days=1),
                    'valid_until': timezone.now() + datetime.timedelta(days=180),
                    'is_active': True,
                }
            )

        # 7. Customer Favorites
        FavoriteRestaurant.objects.get_or_create(user=alice, restaurant=tt)
        FavoriteRestaurant.objects.get_or_create(user=alice, restaurant=kuro)

        # 8. Sample Delivered Order for Alice with Verified Review
        if not Order.objects.filter(customer=alice).exists():
            order_sample = Order.objects.create(
                order_number="SAV-DEMO-001",
                customer=alice,
                restaurant=tt,
                status=Order.Status.DELIVERED,
                saved_address=alice_home,
                recipient_name=alice.get_full_name() or alice.username,
                recipient_phone=alice.phone_number or "+1-555-0192",
                delivery_street=alice_home.street_address,
                delivery_landmark=alice_home.landmark,
                delivery_city=alice_home.city,
                delivery_postal_code=alice_home.postal_code,
                subtotal=Decimal('40.50'),
                packaging_charge=Decimal('1.50'),
                delivery_fee=Decimal('0.00'),  # Free delivery threshold
                tax_amount=Decimal('2.03'),
                discount_amount=Decimal('5.00'),
                final_total=Decimal('39.03'),
                coupon_code_snapshot="FIRSTBITE",
                estimated_delivery_time=timezone.now() - datetime.timedelta(hours=2),
                actual_delivery_time=timezone.now() - datetime.timedelta(hours=2, minutes=5),
            )
            # Items
            o_item = OrderItem.objects.create(
                order=order_sample,
                item=dish_tagliolini,
                item_name_snapshot=dish_tagliolini.name,
                variant_name_snapshot="Standard Portion",
                unit_price_snapshot=dish_tagliolini.base_price,
                quantity=1,
                line_total_snapshot=dish_tagliolini.base_price,
            )
            OrderItemAddOn.objects.create(
                order_item=o_item,
                addon_name_snapshot="Warm Rosemary Focaccia with Sea Salt",
                price_snapshot=Decimal('3.50')
            )
            OrderItem.objects.create(
                order=order_sample,
                item=dish_burrata,
                item_name_snapshot=dish_burrata.name,
                unit_price_snapshot=dish_burrata.base_price,
                quantity=1,
                line_total_snapshot=dish_burrata.base_price,
            )
            # Payment
            Payment.objects.create(
                order=order_sample,
                payment_method=Payment.Method.CARD,
                status=Payment.Status.COMPLETED,
                amount=order_sample.final_total,
                paid_at=timezone.now() - datetime.timedelta(hours=2, minutes=30),
                gateway_payment_id="mock_pay_sample001",
            )
            # Delivery Assignment
            DeliveryAssignment.objects.create(
                order=order_sample,
                partner=sam,
                status=DeliveryAssignment.Status.DELIVERED,
                claimed_at=timezone.now() - datetime.timedelta(hours=2, minutes=25),
                picked_up_at=timezone.now() - datetime.timedelta(hours=2, minutes=15),
                delivered_at=timezone.now() - datetime.timedelta(hours=2, minutes=5),
                delivery_notes="Left in lobby as requested by buzzer note."
            )
            # Status History
            OrderStatusHistory.objects.create(order=order_sample, old_status="NONE", new_status=Order.Status.PLACED, changed_by=alice)
            OrderStatusHistory.objects.create(order=order_sample, old_status=Order.Status.PLACED, new_status=Order.Status.CONFIRMED, changed_by=chef_marco)
            OrderStatusHistory.objects.create(order=order_sample, old_status=Order.Status.CONFIRMED, new_status=Order.Status.DELIVERED, changed_by=sam)

            # Review
            Review.objects.create(
                customer=alice,
                restaurant=tt,
                order=order_sample,
                rating=5,
                title="The most exquisite truffle tagliolini in the city!",
                comment="Arrived steaming hot and fragrant. The focaccia was still crisp and the burrata was divine. Savorly delivery was impeccably fast.",
                moderation_status=Review.ModerationStatus.APPROVED,
                restaurant_reply="Grazie mille Alice! We are delighted you enjoyed our handmade tajarin. Look forward to preparing your next order!",
                restaurant_replied_at=timezone.now() - datetime.timedelta(hours=1),
            )

        self.stdout.write(self.style.SUCCESS("Savorly seed data successfully populated!"))
        self.stdout.write("--------------------------------------------------")
        self.stdout.write("Demo Credentials:")
        self.stdout.write("  Admin:       username='admin', password='admin123'")
        self.stdout.write("  Customer:    username='customer_alice', password='customer123'")
        self.stdout.write("  Customer:    username='customer_bob', password='customer123'")
        self.stdout.write("  Restaurant:  username='chef_marco', password='restaurant123'")
        self.stdout.write("  Courier:     username='courier_sam', password='courier123'")
        self.stdout.write("--------------------------------------------------")
