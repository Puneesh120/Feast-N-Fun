import os
import urllib.request
import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.conf import settings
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


def download_demo_image(url, relative_path):
    """
    Downloads demo image from public CDN and stores in media directory.
    """
    if not url:
        return None
    full_path = settings.MEDIA_ROOT / relative_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    if full_path.exists() and full_path.stat().st_size > 1000:
        return relative_path

    try:
        req = urllib.request.Request(
            url,
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            content = resp.read()
            with open(full_path, 'wb') as f:
                f.write(content)
        return relative_path
    except Exception as e:
        print(f"Notice: Image download for {relative_path} skipped: {e}")
        return None


class Command(BaseCommand):
    help = "Populates Savorly with high-fidelity restaurants, menus, dishes, collections, demo accounts, and real food photography."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Savorly platform database with rich culinary photography..."))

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
            defaults={'dietary_preferences': 'Casual Dining, Burger Enthusiast'}
        )

        # Couriers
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

        # Restaurant Staff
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
            ("Wood-Fired Neapolitan Pizza", "Slow-fermented Caputo dough, San Marzano tomatoes, and buffalo mozzarella."),
            ("Classic French Bistro", "Traditional French cooking techniques, duck confit, and golden truffle frites."),
            ("Japanese Sushi & Omakase", "Edo-style nigiri, seasonal crudo, and crispy nori handrolls."),
            ("Artisan Wagyu Burgers", "Dry-aged heritage beef, butter brioche buns, and gourmet triple-cooked sides."),
            ("Coastal Spice & Curry", "Tantalizing coastal curries, fresh ocean catch, and fragrant aromatic rice."),
            ("Artisan Bakery & Pastries", "Slow-fermented sourdoughs, laminated croissants, and specialty pour-overs."),
            ("Clean Greens & Nourish Bowls", "Vibrant macro-balanced bowls, microgreens, and cold-pressed botanical tonics."),
        ]
        created_cuisines = {}
        for c_name, c_desc in cuisines_data:
            c_obj, _ = Cuisine.objects.get_or_create(name=c_name, defaults={'description': c_desc})
            created_cuisines[c_name] = c_obj

        # 3. Expanded 10 Restaurants with Cover Images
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
                'cover_url': 'https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=800&auto=format&fit=crop&q=80',
                'staff': [(chef_marco, RestaurantStaff.Role.OWNER)],
                'cuisines': [created_cuisines['Italian & Handmade Pasta']],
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
                'cover_url': 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Artisanal Ramen & Broths']],
            },
            {
                'name': 'Via Vesuvio Pizzeria',
                'tagline': 'Authentic wood-fired Neapolitan sourdough pizza.',
                'description': 'Handcrafted in an 850-degree volcanic stone oven using 72-hour slow-fermented organic dough, San Marzano D.O.P. tomatoes, and Campania buffalo mozzarella.',
                'street_address': '225 Bleecker Street',
                'city': 'Metropolis',
                'postal_code': '10014',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'estimated_delivery_min': 20,
                'estimated_delivery_max': 32,
                'minimum_order_amount': Decimal('18.00'),
                'base_delivery_fee': Decimal('2.99'),
                'packaging_fee': Decimal('1.00'),
                'average_rating': Decimal('4.95'),
                'total_reviews': 380,
                'is_featured': True,
                'cover_url': 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Wood-Fired Neapolitan Pizza']],
            },
            {
                'name': "L'Atelier Du Bois",
                'tagline': 'Classic Parisian bistro dining with contemporary craft.',
                'description': 'Refined bistro plates honoring French terroir. Slow-braised meats, crispy roasted duck confit, herb butter escargots, and double-fried truffle frites.',
                'street_address': '95 Franklin Street',
                'city': 'Metropolis',
                'postal_code': '10013',
                'price_tier': Restaurant.PriceTier.PREMIUM,
                'estimated_delivery_min': 30,
                'estimated_delivery_max': 45,
                'minimum_order_amount': Decimal('25.00'),
                'base_delivery_fee': Decimal('3.99'),
                'packaging_fee': Decimal('1.75'),
                'average_rating': Decimal('4.89'),
                'total_reviews': 245,
                'is_featured': True,
                'cover_url': 'https://images.unsplash.com/photo-1550966871-3ed3cdb5ed0c?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Classic French Bistro']],
            },
            {
                'name': 'Kyoto Omakase & Handrolls',
                'tagline': 'Pristine Edo-style nigiri and warm seasoned nori rolls.',
                'description': 'Direct-import Tsukiji seafood carefully cured and paired with Akazu red vinegar seasoned rice. Fresh wasabi root grated to order.',
                'street_address': '160 Prince Street',
                'city': 'Metropolis',
                'postal_code': '10012',
                'price_tier': Restaurant.PriceTier.LUXURY,
                'estimated_delivery_min': 22,
                'estimated_delivery_max': 35,
                'minimum_order_amount': Decimal('30.00'),
                'base_delivery_fee': Decimal('4.50'),
                'packaging_fee': Decimal('2.00'),
                'average_rating': Decimal('4.97'),
                'total_reviews': 290,
                'is_featured': True,
                'cover_url': 'https://images.unsplash.com/photo-1579871494447-9811cf80d66c?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Japanese Sushi & Omakase']],
            },
            {
                'name': 'Smoked Herb & Brioche Burger Co.',
                'tagline': 'Dry-aged heritage beef, caramelized alliums, and toasted brioche.',
                'description': 'Proprietary short-rib & brisket beef blend seared to caramelized crust, served on house-baked golden brioche with rosemary parmesan fries.',
                'street_address': '410 Bowery Street',
                'city': 'Metropolis',
                'postal_code': '10003',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'estimated_delivery_min': 18,
                'estimated_delivery_max': 28,
                'minimum_order_amount': Decimal('15.00'),
                'base_delivery_fee': Decimal('2.49'),
                'packaging_fee': Decimal('1.00'),
                'average_rating': Decimal('4.87'),
                'total_reviews': 415,
                'is_featured': True,
                'cover_url': 'https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Artisan Wagyu Burgers']],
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
                'is_featured': False,
                'cover_url': 'https://images.unsplash.com/photo-1540420773420-3366772f4999?w=800&auto=format&fit=crop&q=80',
                'staff': [(chef_elena, RestaurantStaff.Role.MANAGER)],
                'cuisines': [created_cuisines['Farm-to-Table & Botanical']],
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
                'is_featured': False,
                'cover_url': 'https://images.unsplash.com/photo-1509440159596-0249088772ff?w=800&auto=format&fit=crop&q=80',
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
                'cover_url': 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Clean Greens & Nourish Bowls']],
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
                'cover_url': 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?w=800&auto=format&fit=crop&q=80',
                'staff': [],
                'cuisines': [created_cuisines['Coastal Spice & Curry']],
            },
        ]

        created_restaurants = {}
        for r_info in restaurants_data:
            cover_img_path = download_demo_image(
                r_info['cover_url'],
                f"restaurants/covers/{r_info['name'].lower().replace(' ', '_').replace('\'', '')}.jpg"
            )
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
                    'cover_image': cover_img_path or '',
                    'is_active': True,
                    'is_accepting_orders': True,
                }
            )
            if cover_img_path and not rest.cover_image:
                rest.cover_image = cover_img_path
                rest.save()

            for c_obj in r_info['cuisines']:
                rest.cuisines.add(c_obj)
            for staff_u, s_role in r_info['staff']:
                RestaurantStaff.objects.get_or_create(
                    restaurant=rest,
                    user=staff_u,
                    defaults={'role': s_role, 'is_active': True}
                )
            for day in range(7):
                RestaurantHours.objects.get_or_create(
                    restaurant=rest,
                    day_of_week=day,
                    defaults={
                        'opening_time': datetime.time(9, 30),
                        'closing_time': datetime.time(23, 0),
                        'is_closed': False,
                    }
                )
            created_restaurants[r_info['name']] = rest

        # 4. Detailed Menus with Food Images
        # A) The Truffle Table
        tt = created_restaurants['The Truffle Table']
        cat_pasta, _ = MenuCategory.objects.get_or_create(restaurant=tt, name="Handmade Pastas", defaults={'display_order': 1})
        cat_anti, _ = MenuCategory.objects.get_or_create(restaurant=tt, name="Antipasti & Starters", defaults={'display_order': 2})
        cat_dolci, _ = MenuCategory.objects.get_or_create(restaurant=tt, name="Dolci & Beverages", defaults={'display_order': 3})

        img_tajarin = download_demo_image('https://images.unsplash.com/photo-1621996346565-e3d5d6281699?w=500&auto=format&fit=crop&q=80', 'dishes/tajarin_tartufo.jpg')
        dish_tagliolini, _ = MenuItem.objects.get_or_create(
            restaurant=tt,
            category=cat_pasta,
            name="Tajarin al Tartufo Nero",
            defaults={
                'description': "40-egg-yolk thin tagliolini pasta tossed in mountain cultured butter, Parmigiano-Reggiano Vacche Rosse, and freshly shaved Norcia black truffles.",
                'base_price': Decimal('24.50'),
                'preparation_time_minutes': 16,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 580,
                'image': img_tajarin or '',
            }
        )
        if img_tajarin and not dish_tagliolini.image:
            dish_tagliolini.image = img_tajarin
            dish_tagliolini.save()

        MenuVariant.objects.get_or_create(item=dish_tagliolini, name="Standard Portion", defaults={'price_modifier': Decimal('0.00'), 'is_default': True})
        MenuVariant.objects.get_or_create(item=dish_tagliolini, name="Double Truffle Shaving", defaults={'price_modifier': Decimal('9.00')})
        grp_bread, _ = AddOnGroup.objects.get_or_create(item=dish_tagliolini, name="Accompaniments", defaults={'max_selections': 2})
        AddOn.objects.get_or_create(group=grp_bread, name="Warm Rosemary Focaccia with Sea Salt", defaults={'price': Decimal('3.50')})
        AddOn.objects.get_or_create(group=grp_bread, name="Extra 24-Month Parmigiano Reggiano", defaults={'price': Decimal('2.00')})

        img_burrata = download_demo_image('https://images.unsplash.com/photo-1592417817098-8f3d6910985b?w=500&auto=format&fit=crop&q=80', 'dishes/burrata_figs.jpg')
        dish_burrata, _ = MenuItem.objects.get_or_create(
            restaurant=tt,
            category=cat_anti,
            name="Pugliese Burrata & Charred Figs",
            defaults={
                'description': "Creamy Puglia burrata with caramelized Mission figs, aged balsamic drizzle, wild baby arugula, and toasted hazelnuts.",
                'base_price': Decimal('16.00'),
                'preparation_time_minutes': 10,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'is_gluten_free': True,
                'calories': 420,
                'image': img_burrata or '',
            }
        )
        if img_burrata and not dish_burrata.image:
            dish_burrata.image = img_burrata
            dish_burrata.save()

        img_tiramisu = download_demo_image('https://images.unsplash.com/photo-1571877227200-a0d98ea607e9?w=500&auto=format&fit=crop&q=80', 'dishes/tiramisu.jpg')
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
                'image': img_tiramisu or '',
            }
        )
        if img_tiramisu and not dish_tiramisu.image:
            dish_tiramisu.image = img_tiramisu
            dish_tiramisu.save()

        # B) Kurogane Ramen Lab
        kuro = created_restaurants['Kurogane Ramen Lab']
        cat_ramen, _ = MenuCategory.objects.get_or_create(restaurant=kuro, name="Artisanal Ramen", defaults={'display_order': 1})
        cat_izakaya, _ = MenuCategory.objects.get_or_create(restaurant=kuro, name="Izakaya Bites", defaults={'display_order': 2})

        img_ramen = download_demo_image('https://images.unsplash.com/photo-1552611052-33e04de081de?w=500&auto=format&fit=crop&q=80', 'dishes/tori_paitan.jpg')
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
                'image': img_ramen or '',
            }
        )
        if img_ramen and not dish_tori.image:
            dish_tori.image = img_ramen
            dish_tori.save()

        img_gyoza = download_demo_image('https://images.unsplash.com/photo-1498654896293-37aacf113fd9?w=500&auto=format&fit=crop&q=80', 'dishes/gyoza.jpg')
        dish_gyoza, _ = MenuItem.objects.get_or_create(
            restaurant=kuro,
            category=cat_izakaya,
            name="Crispy Kurobuta Pork Gyoza (6 pcs)",
            defaults={
                'description': "Pan-seared dumplings with lace skirt, filled with seasoned minced Berkshire pork, cabbage, and scallions.",
                'base_price': Decimal('9.50'),
                'preparation_time_minutes': 10,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'calories': 340,
                'image': img_gyoza or '',
            }
        )
        if img_gyoza and not dish_gyoza.image:
            dish_gyoza.image = img_gyoza
            dish_gyoza.save()

        # C) Via Vesuvio Pizzeria
        vesuvio = created_restaurants['Via Vesuvio Pizzeria']
        cat_pizzas, _ = MenuCategory.objects.get_or_create(restaurant=vesuvio, name="Wood-Fired Pizzas", defaults={'display_order': 1})
        img_margherita = download_demo_image('https://images.unsplash.com/photo-1604382355076-af4b0eb60143?w=500&auto=format&fit=crop&q=80', 'dishes/margherita_bufala.jpg')
        dish_margherita, _ = MenuItem.objects.get_or_create(
            restaurant=vesuvio,
            category=cat_pizzas,
            name="Margherita D.O.P. con Bufala",
            defaults={
                'description': "Sweet San Marzano tomato reduction, melted fresh buffalo mozzarella, fresh Genovese basil leaves, and cold-pressed extra virgin olive oil.",
                'base_price': Decimal('19.00'),
                'preparation_time_minutes': 14,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 680,
                'image': img_margherita or '',
            }
        )
        if img_margherita and not dish_margherita.image:
            dish_margherita.image = img_margherita
            dish_margherita.save()

        img_funghi = download_demo_image('https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=500&auto=format&fit=crop&q=80', 'dishes/truffle_pizza.jpg')
        dish_funghi, _ = MenuItem.objects.get_or_create(
            restaurant=vesuvio,
            category=cat_pizzas,
            name="Tartufo & Cremini Wild Mushroom Pizza",
            defaults={
                'description': "Fior di latte cheese, fontina, roasted garlic cream, foraged cremini mushrooms, and white truffle oil drizzle.",
                'base_price': Decimal('23.00'),
                'preparation_time_minutes': 15,
                'dietary_type': MenuItem.DietaryType.VEG,
                'is_featured': True,
                'calories': 720,
                'image': img_funghi or '',
            }
        )
        if img_funghi and not dish_funghi.image:
            dish_funghi.image = img_funghi
            dish_funghi.save()

        # D) L'Atelier Du Bois
        bois = created_restaurants["L'Atelier Du Bois"]
        cat_bistro, _ = MenuCategory.objects.get_or_create(restaurant=bois, name="Bistro Mains", defaults={'display_order': 1})
        img_duck = download_demo_image('https://images.unsplash.com/photo-1514944298352-f67b45465c40?w=500&auto=format&fit=crop&q=80', 'dishes/duck_confit.jpg')
        dish_duck, _ = MenuItem.objects.get_or_create(
            restaurant=bois,
            category=cat_bistro,
            name="Crispy Canard Confit",
            defaults={
                'description': "Slow-cooked heritage duck leg with shatteringly crisp skin, served over rosemary potato purée and cherry port reduction.",
                'base_price': Decimal('28.00'),
                'preparation_time_minutes': 20,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 690,
                'image': img_duck or '',
            }
        )
        if img_duck and not dish_duck.image:
            dish_duck.image = img_duck
            dish_duck.save()

        img_frites = download_demo_image('https://images.unsplash.com/photo-1573080496219-bb080dd4f877?w=500&auto=format&fit=crop&q=80', 'dishes/truffle_frites.jpg')
        dish_frites, _ = MenuItem.objects.get_or_create(
            restaurant=bois,
            category=cat_bistro,
            name="Hand-Cut Truffle Pommes Frites",
            defaults={
                'description': "Triple-cooked Kennebec potatoes tossed in sea salt, thyme, black truffle zest, and served with house garlic aioli.",
                'base_price': Decimal('11.00'),
                'preparation_time_minutes': 8,
                'dietary_type': MenuItem.DietaryType.VEG,
                'calories': 380,
                'image': img_frites or '',
            }
        )
        if img_frites and not dish_frites.image:
            dish_frites.image = img_frites
            dish_frites.save()

        # E) Kyoto Omakase & Handrolls
        omakase = created_restaurants['Kyoto Omakase & Handrolls']
        cat_sushi, _ = MenuCategory.objects.get_or_create(restaurant=omakase, name="Chef Nigiri & Rolls", defaults={'display_order': 1})
        img_handroll = download_demo_image('https://images.unsplash.com/photo-1611143669185-af224c5e3252?w=500&auto=format&fit=crop&q=80', 'dishes/toro_handroll.jpg')
        dish_handroll, _ = MenuItem.objects.get_or_create(
            restaurant=omakase,
            category=cat_sushi,
            name="Bluefin Otoro Crispy Handroll (2 pcs)",
            defaults={
                'description': "Finely minced fatty bluefin tuna, scallions, pickled radish, and seasoned sushi rice wrapped in Ariake roasted nori.",
                'base_price': Decimal('22.00'),
                'preparation_time_minutes': 10,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 320,
                'image': img_handroll or '',
            }
        )
        if img_handroll and not dish_handroll.image:
            dish_handroll.image = img_handroll
            dish_handroll.save()

        img_nigiri = download_demo_image('https://images.unsplash.com/photo-1553621042-f6e147245754?w=500&auto=format&fit=crop&q=80', 'dishes/salmon_nigiri.jpg')
        dish_nigiri, _ = MenuItem.objects.get_or_create(
            restaurant=omakase,
            category=cat_sushi,
            name="Ora King Salmon Nigiri Tasting (5 pcs)",
            defaults={
                'description': "Sustainably raised New Zealand King Salmon brushed with barrel-aged nikiri soy and yuzu kosho.",
                'base_price': Decimal('24.00'),
                'preparation_time_minutes': 12,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'is_featured': True,
                'calories': 360,
                'image': img_nigiri or '',
            }
        )
        if img_nigiri and not dish_nigiri.image:
            dish_nigiri.image = img_nigiri
            dish_nigiri.save()

        # F) Smoked Herb & Brioche Burger Co.
        burger_co = created_restaurants['Smoked Herb & Brioche Burger Co.']
        cat_burgers, _ = MenuCategory.objects.get_or_create(restaurant=burger_co, name="Artisan Wagyu Burgers", defaults={'display_order': 1})
        img_burger = download_demo_image('https://images.unsplash.com/photo-1586190848861-99aa4a171e90?w=500&auto=format&fit=crop&q=80', 'dishes/wagyu_burger.jpg')
        dish_burger, _ = MenuItem.objects.get_or_create(
            restaurant=burger_co,
            category=cat_burgers,
            name="The Heritage Truffle Wagyu Burger",
            defaults={
                'description': "Double smashed American Wagyu beef patties, melted aged Gruyère, sweet caramelized shallot jam, black truffle aioli, on buttered toasted brioche.",
                'base_price': Decimal('19.50'),
                'preparation_time_minutes': 12,
                'dietary_type': MenuItem.DietaryType.NON_VEG,
                'is_featured': True,
                'is_chef_special': True,
                'calories': 790,
                'image': img_burger or '',
            }
        )
        if img_burger and not dish_burger.image:
            dish_burger.image = img_burger
            dish_burger.save()

        # G) Verdant Hearth Bistro
        vh = created_restaurants['Verdant Hearth Bistro']
        cat_vh_mains, _ = MenuCategory.objects.get_or_create(restaurant=vh, name="Hearth Mains", defaults={'display_order': 1})
        img_risotto = download_demo_image('https://images.unsplash.com/photo-1633964913295-ceb43826e7c9?w=500&auto=format&fit=crop&q=80', 'dishes/risotto.jpg')
        dish_risotto, _ = MenuItem.objects.get_or_create(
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
                'image': img_risotto or '',
            }
        )
        if img_risotto and not dish_risotto.image:
            dish_risotto.image = img_risotto
            dish_risotto.save()

        # H) Morningside Sourdough & Café
        ms = created_restaurants['Morningside Sourdough & Café']
        cat_pastry, _ = MenuCategory.objects.get_or_create(restaurant=ms, name="Artisan Pastries & Loaves", defaults={'display_order': 1})
        img_croissant = download_demo_image('https://images.unsplash.com/photo-1555507036-ab1f4038808a?w=500&auto=format&fit=crop&q=80', 'dishes/almond_croissant.jpg')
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
                'image': img_croissant or '',
            }
        )
        if img_croissant and not dish_croissant.image:
            dish_croissant.image = img_croissant
            dish_croissant.save()

        # 5. Curated Collections
        colls = [
            ("Comfort Food Favorites", "comfort-food-favorites", "Dishes that feel like a warm hug on any day of the week.", "Comfort", [tt, kuro, vesuvio, burger_co]),
            ("Fresh and Feel-Good", "fresh-and-feel-good", "Clean, nutrient-dense ingredients sourced straight from ethical growers.", "Vitality", [vh, created_restaurants['Sunlit Botanical Bowls']]),
            ("Under 30 Minutes", "under-30-minutes", "Expedited kitchen prep for when hunger cannot wait.", "Fast Prep", [ms, kuro, burger_co]),
            ("Local Gems", "local-gems", "Neighborhood culinary secrets adored by discerning residents.", "Local", [tt, vh, bois, created_restaurants['Silk & Tamarind Coastal Kitchen']]),
            ("Weekend Indulgence", "weekend-indulgence", "Multi-course feasts, artisanal truffles, and decadent pastries.", "Indulge", [tt, ms, omakase, bois]),
            ("Chef's Picks", "chefs-picks", "Standout dishes hand-selected by executive culinary leaders.", "Curated", [tt, vh, kuro, omakase]),
            ("Late-Night Cravings", "late-night-cravings", "Midnight ramen, piping broth, and savory bites delivered past dark.", "Late Night", [kuro, burger_co]),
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

        # 6. Coupons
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

        self.stdout.write(self.style.SUCCESS("Savorly seeded successfully with 10 restaurants and rich food photography!"))
