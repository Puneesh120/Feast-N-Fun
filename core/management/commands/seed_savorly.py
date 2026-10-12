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
        with urllib.request.urlopen(req, timeout=10) as resp:
            content = resp.read()
            with open(full_path, 'wb') as f:
                f.write(content)
        return relative_path
    except Exception as e:
        print(f"Notice: Image download for {relative_path} skipped: {e}")
        return None


class Command(BaseCommand):
    help = "Populates Savorly with authentic Bengaluru iconic restaurants, dishes, collections, INR pricing, and food photography."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding Savorly platform with Bengaluru's finest restaurants and menus..."))

        # 1. Accounts & Roles
        admin, _ = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@savorly.in',
                'first_name': 'Eleanor',
                'last_name': 'Vance',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
                'phone_number': '+91 98801 12345',
            }
        )
        admin.set_password('admin123')
        admin.save()

        # Customer Alice Rao (Indiranagar, Bengaluru)
        alice, _ = User.objects.get_or_create(
            username='customer_alice',
            defaults={
                'email': 'alice.rao@example.com',
                'first_name': 'Alice',
                'last_name': 'Rao',
                'role': User.Role.CUSTOMER,
                'phone_number': '+91 98450 12345',
            }
        )
        alice.set_password('customer123')
        alice.save()
        CustomerProfile.objects.get_or_create(
            user=alice,
            defaults={'dietary_preferences': 'South Indian, Biryani, Pure Veg & Non-Veg'}
        )

        alice_home, _ = SavedAddress.objects.get_or_create(
            user=alice,
            label=SavedAddress.Label.HOME,
            defaults={
                'recipient_name': 'Alice Rao',
                'phone_number': '+91 98450 12345',
                'street_address': 'Flat 402, Palm Meadows, 12th Main Road, Indiranagar',
                'landmark': 'Near 100ft Road Metro Station',
                'city': 'Bengaluru',
                'state': 'Karnataka',
                'postal_code': '560038',
                'delivery_instructions': 'Take elevator to 4th floor. Ring doorbell.',
                'is_default': True,
            }
        )

        # Customer Bob Sharma (Koramangala, Bengaluru)
        bob, _ = User.objects.get_or_create(
            username='customer_bob',
            defaults={
                'email': 'bob.sharma@example.com',
                'first_name': 'Bob',
                'last_name': 'Sharma',
                'role': User.Role.CUSTOMER,
                'phone_number': '+91 99000 54321',
            }
        )
        bob.set_password('customer123')
        bob.save()
        CustomerProfile.objects.get_or_create(
            user=bob,
            defaults={'dietary_preferences': 'Burger Enthusiast, Late Night Cravings'}
        )

        # Courier Partner (Samson Kumar - Indiranagar Hub)
        sam, _ = User.objects.get_or_create(
            username='courier_sam',
            defaults={
                'email': 'samson.delivery@savorly.in',
                'first_name': 'Samson',
                'last_name': 'Kumar',
                'role': User.Role.DELIVERY_PARTNER,
                'phone_number': '+91 98455 77889',
            }
        )
        sam.set_password('courier123')
        sam.save()
        DeliveryPartnerProfile.objects.get_or_create(
            user=sam,
            defaults={
                'vehicle_type': DeliveryPartnerProfile.VehicleType.SCOOTER,
                'vehicle_number': 'KA-01-EV-4421',
                'license_number': 'KA0120230048123',
                'is_approved': True,
                'is_available': True,
                'total_deliveries': 214,
                'rating': Decimal('4.94'),
            }
        )

        # Restaurant Staff (Chef Ramesh - Meghana Foods)
        chef_marco, _ = User.objects.get_or_create(
            username='chef_marco',
            defaults={
                'email': 'chef.ramesh@meghanafoods.in',
                'first_name': 'Ramesh',
                'last_name': 'Reddy',
                'role': User.Role.RESTAURANT_STAFF,
                'phone_number': '+91 80 4146 3737',
            }
        )
        chef_marco.set_password('restaurant123')
        chef_marco.save()

        # 2. Cuisines
        cuisines_data = [
            ("Andhra", "Fiery spiced Andhra curries, legendary chili chicken, and royal dum biryanis."),
            ("South Indian", "Iconic buttery dosas, fluffy thatte idlis, crispy vadas, and degree filter kaapi."),
            ("Biryani", "Aromatic slow-cooked Dum biryani, Andhra boneless biryani, and seeraga samba varieties."),
            ("North Indian & Mughlai", "Velvety butter gravies, clay oven tandoori kebabs, and rumali rotis."),
            ("Burgers & Fast Food", "Gourmet brioche burgers, loaded peri peri fries, and crispy wings."),
            ("Wood-Fired Pizza", "Artisanal hand-stretched sourdough pizzas with authentic Italian crusts."),
            ("Desserts & Ice Cream", "Legendary Death By Chocolate, hot chocolate fudge, and rich badam halwa."),
            ("Bakery & Cafe", "European red velvet bakes, flaky croissants, and specialty artisanal coffees."),
            ("Pure Veg Heritage", "100% traditional pure vegetarian recipes cooked with pure country ghee."),
            ("Healthy & Bowls", "Nutrient-rich salad bowls, cold-pressed juices, and farm-fresh grain bowls."),
        ]

        cuisines = {}
        for name, desc in cuisines_data:
            c, _ = Cuisine.objects.get_or_create(name=name, defaults={'description': desc})
            cuisines[name] = c

        # 3. Bengaluru Food Photos Mapping (Tested high-res food CDN)
        img_biryani = download_demo_image("https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=800&q=80", "dishes/biryani.jpg")
        img_dosa = download_demo_image("https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=800&q=80", "dishes/dosa.jpg")
        img_idli = download_demo_image("https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=800&q=80", "dishes/idli.jpg")
        img_burger = download_demo_image("https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=800&q=80", "dishes/burger.jpg")
        img_pizza = download_demo_image("https://images.unsplash.com/photo-1513104890138-7c749659a591?w=800&q=80", "dishes/pizza.jpg")
        img_dessert = download_demo_image("https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=800&q=80", "dishes/dessert.jpg")
        img_thali = download_demo_image("https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=800&q=80", "dishes/thali.jpg")
        img_tandoori = download_demo_image("https://images.unsplash.com/photo-1599488615731-7e5c2823ff28?w=800&q=80", "dishes/tandoori.jpg")
        img_pasta = download_demo_image("https://images.unsplash.com/photo-1551183053-bf91a1d81141?w=800&q=80", "dishes/pasta.jpg")
        img_coffee = download_demo_image("https://images.unsplash.com/photo-1514432324607-a09d9b4aefdd?w=800&q=80", "dishes/coffee.jpg")

        # Restaurant Covers
        cover_meghana = download_demo_image("https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?w=1200&q=80", "restaurants/covers/meghana.jpg")
        cover_vidyarthi = download_demo_image("https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=1200&q=80", "restaurants/covers/vidyarthi.jpg")
        cover_truffles = download_demo_image("https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=1200&q=80", "restaurants/covers/truffles.jpg")
        cover_rameshwaram = download_demo_image("https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=1200&q=80", "restaurants/covers/rameshwaram.jpg")
        cover_nagarjuna = download_demo_image("https://images.unsplash.com/photo-1589302168068-964664d93dc0?w=1200&q=80", "restaurants/covers/nagarjuna.jpg")
        cover_ctr = download_demo_image("https://images.unsplash.com/photo-1668236543090-82eba5ee5976?w=1200&q=80", "restaurants/covers/ctr.jpg")
        cover_empire = download_demo_image("https://images.unsplash.com/photo-1599488615731-7e5c2823ff28?w=1200&q=80", "restaurants/covers/empire.jpg")
        cover_cornerhouse = download_demo_image("https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=1200&q=80", "restaurants/covers/cornerhouse.jpg")
        cover_toit = download_demo_image("https://images.unsplash.com/photo-1513104890138-7c749659a591?w=1200&q=80", "restaurants/covers/toit.jpg")
        cover_glens = download_demo_image("https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=1200&q=80", "restaurants/covers/glens.jpg")

        # 4. Bengaluru Restaurant Specs
        restaurant_specs = [
            {
                "name": "Meghana Foods",
                "slug": "meghana-foods",
                "tagline": "Legendary Andhra Biryanis & Fiery Spiced Specialties",
                "desc": "Bengaluru's most celebrated destination for authentic Andhra style biryani, tender boneless chicken roasts, spicy lemon chicken, and rich paneer preparations.",
                "cover": cover_meghana,
                "street": "124, 1st Cross, 5th Block, Koramangala",
                "city": "Bengaluru",
                "postal": "560095",
                "cuisines": ["Andhra", "Biryani", "South Indian"],
                "price_tier": "₹₹",
                "min_order": Decimal('150.00'),
                "deliv_fee": Decimal('35.00'),
                "pack_fee": Decimal('15.00'),
                "est_min": 25,
                "est_max": 35,
                "rating": Decimal('4.65'),
                "reviews_count": 12480,
                "is_featured": True,
                "categories": [
                    {
                        "name": "Legendary Biryanis",
                        "desc": "Slow-cooked fragrant long-grain basmati layered with signature secret Andhra spices.",
                        "items": [
                            {
                                "name": "Meghana Special Chicken Biryani",
                                "desc": "Bestseller. Tender boneless chicken chunks marinated in secret Andhra masala, layered over fragrant ghee basmati rice. Served with spicy salan and raita.",
                                "price": Decimal('330.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 20,
                                "image": img_biryani,
                                "variants": [("Regular (Serves 1-2)", Decimal('0.00')), ("Large (Serves 2-3)", Decimal('120.00'))],
                                "addons": [("Extra Andhra Salan (Gravy)", Decimal('30.00')), ("Chilled Boondi Raita", Decimal('40.00')), ("Boiled Egg (2 pcs)", Decimal('30.00'))]
                            },
                            {
                                "name": "Meghana Special Boneless Paneer Biryani",
                                "desc": "Soft cubes of fresh Malai paneer simmered in rich tomato gravy and layered with aromatic saffron basmati rice.",
                                "price": Decimal('280.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 20,
                                "image": img_biryani,
                                "variants": [],
                                "addons": [("Extra Chilled Raita", Decimal('40.00')), ("Fried Onion Birista", Decimal('25.00'))]
                            },
                            {
                                "name": "Andhra Mutton Dum Biryani",
                                "desc": "Succulent prime goat mutton pieces slow-cooked with basmati rice on dum with fresh mint, coriander, and spices.",
                                "price": Decimal('390.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": False,
                                "prep": 25,
                                "image": img_biryani,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    },
                    {
                        "name": "Andhra Starters & Curries",
                        "desc": "Fiery pan-tossed appetizers and homestyle coastal gravies.",
                        "items": [
                            {
                                "name": "Andhra Chilli Chicken",
                                "desc": "World-famous green chili marinated chicken shallow-fried with curry leaves, crushed garlic, and black pepper.",
                                "price": Decimal('290.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 15,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Chicken 65 (Boneless)",
                                "desc": "Crispy, tangy boneless chicken spiced with red chili paste, ginger, garlic, and fresh curry leaves.",
                                "price": Decimal('290.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": False,
                                "prep": 15,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Crispy Paneer 65",
                                "desc": "Golden fried cottage cheese bites tossed in hot and tangy tempering with green chilies.",
                                "price": Decimal('250.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 15,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Andhra Chicken Curry with Malabar Parotta (2 pcs)",
                                "desc": "Fiery home-style chicken curry served with flaky, multi-layered Kerala parottas.",
                                "price": Decimal('310.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 18,
                                "image": img_thali,
                                "variants": [],
                                "addons": [("Extra Malabar Parotta (1 pc)", Decimal('35.00'))]
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Vidyarthi Bhavan",
                "slug": "vidyarthi-bhavan",
                "tagline": "Serving Heritage Golden Ghee Dosas Since 1943",
                "desc": "An iconic Basavanagudi institution beloved for thick, golden-crispy ghee masala dosas, fluffy medu vadas, melt-in-mouth kesari bath, and aromatic filter kaapi.",
                "cover": cover_vidyarthi,
                "street": "32, Gandhi Bazaar Main Road, Basavanagudi",
                "city": "Bengaluru",
                "postal": "560004",
                "cuisines": ["South Indian", "Pure Veg Heritage"],
                "price_tier": "₹",
                "min_order": Decimal('99.00'),
                "deliv_fee": Decimal('30.00'),
                "pack_fee": Decimal('10.00'),
                "est_min": 20,
                "est_max": 30,
                "rating": Decimal('4.85'),
                "reviews_count": 18900,
                "is_featured": True,
                "categories": [
                    {
                        "name": "Heritage Dosas & Tiffins",
                        "desc": "Classic tiffin recipes perfected over eight decades.",
                        "items": [
                            {
                                "name": "Legendary Ghee Masala Dosa",
                                "desc": "Thick, crispy exterior with a soft pillowy core, roasted generously in pure country ghee, folded with seasoned potato sagu, served with fresh coconut chutney.",
                                "price": Decimal('85.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 15,
                                "image": img_dosa,
                                "variants": [],
                                "addons": [("Extra Pure Country Ghee", Decimal('20.00')), ("Extra Coconut Chutney", Decimal('15.00'))]
                            },
                            {
                                "name": "Crispy Medu Vada (2 pcs)",
                                "desc": "Golden crunchy lentil fritters spiced with black peppercorns, curry leaves, and green chili. Served piping hot with chutney and sambar.",
                                "price": Decimal('55.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 10,
                                "image": img_idli,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Poori Saagu (3 pcs)",
                                "desc": "Puffed whole wheat golden pooris served with lightly spiced mixed vegetable and potato sagu.",
                                "price": Decimal('75.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 12,
                                "image": img_thali,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Rava Vada (2 pcs)",
                                "desc": "Crispy semolina and curd savory donuts with fresh ginger, cilantro, and coconut slivers.",
                                "price": Decimal('60.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 10,
                                "image": img_idli,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    },
                    {
                        "name": "Sweets & Filter Kaapi",
                        "desc": "Traditional morning sweets and fresh degree brew.",
                        "items": [
                            {
                                "name": "Classic Kesari Bath",
                                "desc": "Rich semolina halwa cooked in pure ghee, saffron strands, plump golden raisins, and roasted cashew nuts.",
                                "price": Decimal('50.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 8,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Traditional Degree Filter Kaapi",
                                "desc": "Authentic strong South Indian filter coffee brewed with fresh chicory blend and frothy hot milk in a traditional dabara.",
                                "price": Decimal('40.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 5,
                                "image": img_coffee,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Truffles",
                "slug": "truffles",
                "tagline": "Bengaluru's Beloved Burger & Thick Shake Destination",
                "desc": "Famous for juicy handcrafted burgers, loaded fries, creamy thick shakes, and decadent Dutch truffle chocolate cake.",
                "cover": cover_truffles,
                "street": "28, St. Marks Road, Shanthala Nagar, Ashok Nagar",
                "city": "Bengaluru",
                "postal": "560001",
                "cuisines": ["Burgers & Fast Food", "Desserts & Ice Cream"],
                "price_tier": "₹₹",
                "min_order": Decimal('150.00'),
                "deliv_fee": Decimal('35.00'),
                "pack_fee": Decimal('15.00'),
                "est_min": 25,
                "est_max": 40,
                "rating": Decimal('4.72'),
                "reviews_count": 15200,
                "is_featured": True,
                "categories": [
                    {
                        "name": "Gourmet Burgers",
                        "desc": "Handmade patties served on toasted brioche buns with signature dressings.",
                        "items": [
                            {
                                "name": "All American Cheese Burger",
                                "desc": "Juicy grilled patty with melted sharp cheddar cheese, gherkins, fresh lettuce, and Truffles secret burger sauce.",
                                "price": Decimal('260.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 18,
                                "image": img_burger,
                                "variants": [("Single Patty (Base)", Decimal('0.00')), ("Double Patty & Extra Cheese", Decimal('90.00'))],
                                "addons": [("Crispy French Fries Addon", Decimal('60.00')), ("Extra Melted Cheddar Slice", Decimal('35.00')), ("Crispy Bacon Strips", Decimal('50.00'))]
                            },
                            {
                                "name": "Peri Peri Chicken Burger",
                                "desc": "Crispy fried chicken breast dredged in spicy African peri-peri glaze with crunchy lettuce and herb mayo.",
                                "price": Decimal('250.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 18,
                                "image": img_burger,
                                "variants": [],
                                "addons": [("Extra Jalapenos", Decimal('25.00'))]
                            },
                            {
                                "name": "Truffles Crunchy Veg Burger",
                                "desc": "Spiced mixed vegetable crispy cutlet, slice of cheese, iceberg lettuce, and chipotle mayo on toasted sesame bun.",
                                "price": Decimal('190.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 15,
                                "image": img_burger,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    },
                    {
                        "name": "Sides, Shakes & Desserts",
                        "desc": "Thick milkshakes, crunchy appetizers, and cakes.",
                        "items": [
                            {
                                "name": "Ferrero Rocher Thick Shake",
                                "desc": "Creamy decadent shake blended with whole Ferrero Rocher chocolates, vanilla bean ice cream, and hazelnut spread.",
                                "price": Decimal('220.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 8,
                                "image": img_coffee,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Dutch Truffle Dark Chocolate Cake (Slice)",
                                "desc": "Rich, silky dark chocolate ganache layered between moist devil's food sponge cake.",
                                "price": Decimal('160.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 5,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Spicy Jalapeno & Cheese Poppers (6 pcs)",
                                "desc": "Golden fried cheese bites with molten cheddar and chopped fiery pickled jalapenos.",
                                "price": Decimal('180.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 12,
                                "image": img_burger,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "The Rameshwaram Cafe",
                "slug": "the-rameshwaram-cafe",
                "tagline": "Pure Desi Ghee South Indian Culinary Magic",
                "desc": "Indiranagar's sensation serving giant Ghee Podi Thatte Idlis, garlic roast dosas, button idlis tossed in sizzling clarified butter, and rich jaggery filter coffee.",
                "cover": cover_rameshwaram,
                "street": "2984, 12th Main Rd, HAL 2nd Stage, Indiranagar",
                "city": "Bengaluru",
                "postal": "560008",
                "cuisines": ["South Indian", "Pure Veg Heritage"],
                "price_tier": "₹",
                "min_order": Decimal('99.00'),
                "deliv_fee": Decimal('30.00'),
                "pack_fee": Decimal('10.00'),
                "est_min": 20,
                "est_max": 30,
                "rating": Decimal('4.74'),
                "reviews_count": 22100,
                "is_featured": True,
                "categories": [
                    {
                        "name": "Ghee Specials & Thatte Idli",
                        "desc": "Fresh steamed idlis and dosas drenched in pure desi ghee and fiery gun-powder.",
                        "items": [
                            {
                                "name": "Ghee Podi Thatte Idli (Plate)",
                                "desc": "Giant, pillow-soft steamed thatte idli drenched in aromatic desi ghee and fiery karam podi (gunpowder). Served with spicy red and coconut chutneys.",
                                "price": Decimal('90.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 10,
                                "image": img_idli,
                                "variants": [],
                                "addons": [("Extra Desi Ghee (Ladle)", Decimal('25.00')), ("Extra Karam Podi", Decimal('20.00'))]
                            },
                            {
                                "name": "Ghee Podi Masala Dosa",
                                "desc": "Crispy golden crepe smeared with spicy red chili garlic chutney and spiced podi, roasted generously in pure country ghee.",
                                "price": Decimal('130.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 12,
                                "image": img_dosa,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Ghee Pudi Button Idlis (14 pcs)",
                                "desc": "Miniature button idlis tossed in sizzling desi ghee and spicy podi with curry leaves and mustard seeds.",
                                "price": Decimal('110.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 10,
                                "image": img_idli,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Garlic Roast Dosa",
                                "desc": "Super crispy ghee-roasted dosa infused with fresh garlic podi paste and seasoned potato mash.",
                                "price": Decimal('140.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 12,
                                "image": img_dosa,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    },
                    {
                        "name": "Morning Classics & Kaapi",
                        "desc": "Authentic pongal and bellam filter brew.",
                        "items": [
                            {
                                "name": "Ven Pongal with Desi Ghee",
                                "desc": "Creamy rice and yellow moong dal porridge tempered with black peppercorns, cumin, ginger, and fried cashews.",
                                "price": Decimal('95.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 8,
                                "image": img_thali,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Special Bellam Filter Coffee",
                                "desc": "Freshly brewed degree filter kaapi sweetened with organic jaggery (bellam) for an authentic South Indian morning.",
                                "price": Decimal('45.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 5,
                                "image": img_coffee,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Nagarjuna",
                "slug": "nagarjuna",
                "tagline": "Authentic Andhra Banana Leaf Feasts & Fiery Roasts",
                "desc": "The ultimate destination for the legendary Andhra Bhojanam (Meals), Nagarjuna Chili Chicken, pepper mutton sukka, and tangy Gongura chicken.",
                "cover": cover_nagarjuna,
                "street": "44/1, Residency Road, Shanthala Nagar",
                "city": "Bengaluru",
                "postal": "560025",
                "cuisines": ["Andhra", "Biryani", "South Indian"],
                "price_tier": "₹₹",
                "min_order": Decimal('180.00'),
                "deliv_fee": Decimal('40.00'),
                "pack_fee": Decimal('20.00'),
                "est_min": 30,
                "est_max": 45,
                "rating": Decimal('4.60'),
                "reviews_count": 9800,
                "is_featured": False,
                "categories": [
                    {
                        "name": "Andhra Bhojanam & Curries",
                        "desc": "Royal Andhra meals, roasted meats, and spicy gravies.",
                        "items": [
                            {
                                "name": "Nagarjuna Royal Andhra Meal (Bhojanam)",
                                "desc": "The quintessential feast: fragrant steamed Sona Masoori rice, gun powder (podi), pure ghee, dal (pappu), spicy sambar, pepper rasam, kootu, majjiga pulusu, curd, and papad.",
                                "price": Decimal('340.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 15,
                                "image": img_thali,
                                "variants": [],
                                "addons": [("Extra Podi & Ghee Cup", Decimal('35.00')), ("Spicy Andhra Pickle (100g)", Decimal('50.00'))]
                            },
                            {
                                "name": "Chilli Chicken (Nagarjuna Style)",
                                "desc": "World famous green chili chicken shallow-fried to perfection with fresh curry leaves and garlic.",
                                "price": Decimal('310.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 15,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Chicken Nagarjuna Roast",
                                "desc": "Tender chicken morsels roasted dry with caramelized shallots, black pepper, and whole spices.",
                                "price": Decimal('320.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": False,
                                "prep": 18,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Andhra Mutton Sukka",
                                "desc": "Slow-cooked baby goat mutton roasted in dry coconut, red chilies, and roasted coriander seeds.",
                                "price": Decimal('440.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 22,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Gongura Chicken Curry",
                                "desc": "Traditional Andhra chicken curry cooked with tangy sorrel leaves (gongura), green chilies, and rustic spices.",
                                "price": Decimal('330.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": False,
                                "prep": 20,
                                "image": img_thali,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "CTR - Shri Sagar",
                "slug": "ctr-shri-sagar",
                "tagline": "Home of Bengaluru's Legendary Benne Masala Dosa Since 1920",
                "desc": "A centenarian culinary landmark in Malleshwaram renowned for Benne Masala Dosa with pure white fresh butter, crispy Maddur vadas, Mangalore bajjis, and badam halwa.",
                "cover": cover_ctr,
                "street": "7th Cross Rd, Malleshwaram",
                "city": "Bengaluru",
                "postal": "560003",
                "cuisines": ["South Indian", "Pure Veg Heritage"],
                "price_tier": "₹",
                "min_order": Decimal('99.00'),
                "deliv_fee": Decimal('30.00'),
                "pack_fee": Decimal('10.00'),
                "est_min": 20,
                "est_max": 30,
                "rating": Decimal('4.90'),
                "reviews_count": 16500,
                "is_featured": True,
                "categories": [
                    {
                        "name": "Iconic Benne Dosas & Snacks",
                        "desc": "Malleshwaram's century-old tiffin delicacies.",
                        "items": [
                            {
                                "name": "Benne Masala Dosa (Butter Masala Dosa)",
                                "desc": "Crispy golden exterior roasted with a generous dollop of pure white homemade butter, folded over spiced potato mash, served with signature coconut and mint chutney.",
                                "price": Decimal('90.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 12,
                                "image": img_dosa,
                                "variants": [],
                                "addons": [("Extra White Butter (Dollop)", Decimal('20.00'))]
                            },
                            {
                                "name": "Benne Plain Dosa",
                                "desc": "Feather-light crispy dosa roasted with white butter and served with two varieties of freshly ground chutney.",
                                "price": Decimal('80.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 10,
                                "image": img_dosa,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Mangalore Bajji / Goli Baje (6 pcs)",
                                "desc": "Fluffy, deep-fried savory dough balls seasoned with green chili, chopped ginger, and coconut bits.",
                                "price": Decimal('65.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 8,
                                "image": img_idli,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Crispy Maddur Vada (2 pcs)",
                                "desc": "Karnataka's regional crunchy snack made with semolina, onions, curry leaves, and spices.",
                                "price": Decimal('55.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 8,
                                "image": img_idli,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    },
                    {
                        "name": "Desserts & Filter Coffee",
                        "desc": "Rich badam halwa and fresh chicory-free coffee.",
                        "items": [
                            {
                                "name": "Rich Ghee Badam Halwa",
                                "desc": "Decadent almond paste slow-simmered in pure country ghee, sweetened with raw sugar and infused with saffron.",
                                "price": Decimal('80.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 5,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Fresh Filter Coffee",
                                "desc": "Strong fresh milk filter coffee brewed in authentic brass filter.",
                                "price": Decimal('35.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 5,
                                "image": img_coffee,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Empire Restaurant",
                "slug": "empire-restaurant",
                "tagline": "Bengaluru's Midnight Dining Pioneer — Ghee Rice & Kebabs",
                "desc": "Serving late into the night across Bengaluru. Renowned for aromatic Ghee Rice with Chicken Kebab, tandoori specialties, and shawarma rolls.",
                "cover": cover_empire,
                "street": "36, Church Street, Shanthala Nagar",
                "city": "Bengaluru",
                "postal": "560001",
                "cuisines": ["North Indian & Mughlai", "Biryani"],
                "price_tier": "₹₹",
                "min_order": Decimal('150.00'),
                "deliv_fee": Decimal('35.00'),
                "pack_fee": Decimal('15.00'),
                "est_min": 25,
                "est_max": 35,
                "rating": Decimal('4.45'),
                "reviews_count": 14100,
                "is_featured": False,
                "categories": [
                    {
                        "name": "Empire Combos & Kebabs",
                        "desc": "Midnight classics loved by nocturnal foodies.",
                        "items": [
                            {
                                "name": "Empire Ghee Rice with Chicken Kebab Combo",
                                "desc": "Fragrant Jeerakasala ghee rice paired with signature crispy red fried chicken kebab, rich dalcha gravy, and onion salad.",
                                "price": Decimal('290.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 15,
                                "image": img_biryani,
                                "variants": [],
                                "addons": [("Extra Chicken Kebab (4 pcs)", Decimal('120.00')), ("Extra Dalcha Gravy", Decimal('30.00'))]
                            },
                            {
                                "name": "Empire Special Butter Dosa (Late Night)",
                                "desc": "Soft yet crispy griddled dosa slathered with rich butter, served with mutton or veg gravy.",
                                "price": Decimal('95.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 12,
                                "image": img_dosa,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Chicken Shawarma Roll (Jumbo)",
                                "desc": "Slow-roasted marinated chicken shaved into thin rumali roti with garlic toum, french fries, and pickled cucumbers.",
                                "price": Decimal('160.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 10,
                                "image": img_burger,
                                "variants": [],
                                "addons": [("Extra Garlic Toum Mayo", Decimal('25.00'))]
                            },
                            {
                                "name": "Tandoori Chicken (Half)",
                                "desc": "Chicken legs marinated in spiced yogurt and Kashmiri red chili, charred in traditional clay oven.",
                                "price": Decimal('280.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": False,
                                "prep": 20,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Paneer Butter Masala with 2 Butter Naans",
                                "desc": "Cubes of paneer in rich tomato, cashew, and butter gravy with hot clay-oven baked garlic butter naans.",
                                "price": Decimal('270.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 15,
                                "image": img_thali,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Corner House Ice Cream",
                "slug": "corner-house-ice-cream",
                "tagline": "Home of Death By Chocolate — Bengaluru's Favorite Sundaes",
                "desc": "An iconic Bengaluru dessert institution since 1982. Known for the legendary DBC (Death By Chocolate), Hot Chocolate Fudge, and fruit trifles.",
                "cover": cover_cornerhouse,
                "street": "4, Residency Road / Lavelle Road Junction",
                "city": "Bengaluru",
                "postal": "560025",
                "cuisines": ["Desserts & Ice Cream"],
                "price_tier": "₹₹",
                "min_order": Decimal('120.00'),
                "deliv_fee": Decimal('30.00'),
                "pack_fee": Decimal('15.00'),
                "est_min": 20,
                "est_max": 30,
                "rating": Decimal('4.92'),
                "reviews_count": 25000,
                "is_featured": True,
                "categories": [
                    {
                        "name": "Signature Ice Cream Sundaes",
                        "desc": "Generous scoops layered with rich homemade fudge and toppings.",
                        "items": [
                            {
                                "name": "Death By Chocolate (DBC)",
                                "desc": "The crown jewel of Bengaluru desserts: moist dark chocolate cake smothered with rich vanilla ice cream, hot chocolate fudge, roasted peanuts, and maraschino cherries.",
                                "price": Decimal('240.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 8,
                                "image": img_dessert,
                                "variants": [("Classic DBC", Decimal('0.00')), ("Double Fudge DBC", Decimal('40.00'))],
                                "addons": [("Extra Molten Hot Fudge", Decimal('35.00')), ("Roasted Almond Topping", Decimal('30.00'))]
                            },
                            {
                                "name": "Hot Chocolate Fudge (HCF)",
                                "desc": "Two generous scoops of vanilla bean ice cream drowned in thick boiling-hot chocolate fudge and roasted cashew nuts.",
                                "price": Decimal('170.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 6,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Warm Apple Pie with Vanilla Ice Cream",
                                "desc": "Cinnamon and nutmeg spiced apple pie served warm alongside a cold scoop of rich vanilla cream.",
                                "price": Decimal('190.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 8,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Brownie Bomb Sundae",
                                "desc": "Warm chocolate walnut brownie topped with Belgian chocolate scoop and hot caramel drizzle.",
                                "price": Decimal('210.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 8,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Toit Brewpub & Kitchen",
                "slug": "toit-brewpub-kitchen",
                "tagline": "Wood-Fired Artisanal Pizzas & Indiranagar's Favorite Pub Bites",
                "desc": "Indiranagar's famed neighborhood pub and kitchen, famous for hand-stretched thin crust wood-fired pizzas, loaded nachos, and spicy chicken wings.",
                "cover": cover_toit,
                "street": "298, 100 Feet Rd, Near KFC Signal, Indiranagar",
                "city": "Bengaluru",
                "postal": "560038",
                "cuisines": ["Wood-Fired Pizza", "Burgers & Fast Food"],
                "price_tier": "₹₹₹",
                "min_order": Decimal('250.00'),
                "deliv_fee": Decimal('40.00'),
                "pack_fee": Decimal('20.00'),
                "est_min": 30,
                "est_max": 45,
                "rating": Decimal('4.80'),
                "reviews_count": 11000,
                "is_featured": False,
                "categories": [
                    {
                        "name": "Wood-Fired Thin Crust Pizzas",
                        "desc": "Hand-stretched 11-inch sourdough pizzas baked in brick ovens.",
                        "items": [
                            {
                                "name": "Toit Special Wood-Fired Pizza (11-inch)",
                                "desc": "Smoked chicken, sun-dried tomatoes, roasted garlic, basil leaves, and creamy fior di latte mozzarella on crispy thin crust.",
                                "price": Decimal('480.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 20,
                                "image": img_pizza,
                                "variants": [],
                                "addons": [("Extra Mozzarella Cheese", Decimal('60.00')), ("Truffle Oil Drizzle", Decimal('50.00'))]
                            },
                            {
                                "name": "Four Cheese Margherita Pizza (11-inch)",
                                "desc": "San Marzano tomato base, fresh buffalo mozzarella, aged parmesan, cheddar, and fresh basil.",
                                "price": Decimal('420.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "prep": 18,
                                "image": img_pizza,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    },
                    {
                        "name": "Pub Bites & Starters",
                        "desc": "Finger foods and appetizers.",
                        "items": [
                            {
                                "name": "Spicy Buffalo Chicken Wings (8 pcs)",
                                "desc": "Crispy chicken wings tossed in fiery red cayenne hot sauce, served with blue cheese dip and celery sticks.",
                                "price": Decimal('340.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 15,
                                "image": img_tandoori,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Loaded Baked Nachos with Guacamole",
                                "desc": "Stone-ground tortilla chips smothered in black beans, molten queso, pickled jalapenos, sour cream, and fresh avocado dip.",
                                "price": Decimal('310.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 15,
                                "image": img_pizza,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Truffle Parmesan Hand-Cut Fries",
                                "desc": "Crisp skin-on Idaho potato fries tossed in Italian white truffle oil and freshly grated grana padano.",
                                "price": Decimal('230.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 12,
                                "image": img_burger,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            },
            {
                "name": "Glen's Bakehouse",
                "slug": "glens-bakehouse",
                "tagline": "Artisanal Bakes, Red Velvet Cupcakes & Italian Comforts",
                "desc": "A charming European cafe and bakehouse famous for signature miniature red velvet cupcakes, pot pies, creamy pastas, and artisanal desserts.",
                "cover": cover_glens,
                "street": "24/1, Lavelle Road, Shanthala Nagar",
                "city": "Bengaluru",
                "postal": "560001",
                "cuisines": ["Bakery & Cafe", "Desserts & Ice Cream"],
                "price_tier": "₹₹",
                "min_order": Decimal('150.00'),
                "deliv_fee": Decimal('35.00'),
                "pack_fee": Decimal('15.00'),
                "est_min": 25,
                "est_max": 35,
                "rating": Decimal('4.70'),
                "reviews_count": 8900,
                "is_featured": False,
                "categories": [
                    {
                        "name": "Artisanal Bakes & Desserts",
                        "desc": "Fresh bakery staples, pastas, and coffee.",
                        "items": [
                            {
                                "name": "Signature Red Velvet Cupcake (Pack of 2)",
                                "desc": "Bengaluru's favorite ruby sponge cupcake topped with velvety whipped cream cheese frosting.",
                                "price": Decimal('160.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": True,
                                "is_chef_special": True,
                                "prep": 5,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Chicken & Mushroom Pot Pie",
                                "desc": "Flaky golden puff pastry dome over slow-simmered chicken breast, button mushrooms, and rosemary cream.",
                                "price": Decimal('270.00'),
                                "diet": MenuItem.DietaryType.NON_VEG,
                                "is_featured": True,
                                "prep": 18,
                                "image": img_pasta,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Creamy Pesto Penne Pasta with Garlic Bread",
                                "desc": "Penne tossed in fragrant genovese basil pesto, pine nuts, extra virgin olive oil, and parmesan. Served with 2 slices of garlic baguette.",
                                "price": Decimal('290.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 18,
                                "image": img_pasta,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Butter Croissant with Hazelnut Chocolate",
                                "desc": "Golden flaky French butter croissant stuffed with rich molten chocolate hazelnut filling.",
                                "price": Decimal('140.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 6,
                                "image": img_dessert,
                                "variants": [],
                                "addons": []
                            },
                            {
                                "name": "Glen's Iced Caramel Macchiato",
                                "desc": "Chilled double-shot espresso poured over iced milk with vanilla syrup and sweet caramel crosshatch.",
                                "price": Decimal('180.00'),
                                "diet": MenuItem.DietaryType.VEG,
                                "is_featured": False,
                                "prep": 5,
                                "image": img_coffee,
                                "variants": [],
                                "addons": []
                            }
                        ]
                    }
                ]
            }
        ]

        created_restaurants = []

        for spec in restaurant_specs:
            rest, _ = Restaurant.objects.get_or_create(
                slug=spec['slug'],
                defaults={
                    'name': spec['name'],
                    'tagline': spec['tagline'],
                    'description': spec['desc'],
                    'cover_image': spec['cover'],
                    'street_address': spec['street'],
                    'city': spec['city'],
                    'state': 'Karnataka',
                    'postal_code': spec['postal'],
                    'price_tier': spec['price_tier'],
                    'minimum_order_amount': spec['min_order'],
                    'base_delivery_fee': spec['deliv_fee'],
                    'packaging_fee': spec['pack_fee'],
                    'estimated_delivery_min': spec['est_min'],
                    'estimated_delivery_max': spec['est_max'],
                    'average_rating': spec['rating'],
                    'is_featured': spec['is_featured'],
                    'is_active': True,
                    'is_accepting_orders': True,
                }
            )
            # Update attributes
            rest.name = spec['name']
            rest.tagline = spec['tagline']
            rest.description = spec['desc']
            if spec['cover']:
                rest.cover_image = spec['cover']
            rest.street_address = spec['street']
            rest.city = spec['city']
            rest.state = 'Karnataka'
            rest.postal_code = spec['postal']
            rest.price_tier = spec['price_tier']
            rest.minimum_order_amount = spec['min_order']
            rest.base_delivery_fee = spec['deliv_fee']
            rest.packaging_fee = spec['pack_fee']
            rest.estimated_delivery_min = spec['est_min']
            rest.estimated_delivery_max = spec['est_max']
            rest.average_rating = spec['rating']
            rest.is_featured = spec['is_featured']
            rest.is_active = True
            rest.is_accepting_orders = True
            rest.save()

            # Attach cuisines
            rest.cuisines.clear()
            for c_name in spec['cuisines']:
                if c_name in cuisines:
                    rest.cuisines.add(cuisines[c_name])

            # Operating hours
            for day_idx in range(7):
                RestaurantHours.objects.get_or_create(
                    restaurant=rest,
                    day_of_week=day_idx,
                    defaults={
                        'opening_time': datetime.time(8, 0),
                        'closing_time': datetime.time(23, 30),
                        'is_closed': False
                    }
                )

            # Link chef Ramesh to Meghana Foods
            if rest.slug == 'meghana-foods':
                RestaurantStaff.objects.get_or_create(
                    restaurant=rest,
                    user=chef_marco,
                    defaults={'role': RestaurantStaff.Role.CHEF, 'is_active': True}
                )

            # Populate Categories and Dishes
            for cat_idx, cat_spec in enumerate(spec['categories']):
                cat, _ = MenuCategory.objects.get_or_create(
                    restaurant=rest,
                    name=cat_spec['name'],
                    defaults={'description': cat_spec['desc'], 'display_order': cat_idx}
                )
                cat.description = cat_spec['desc']
                cat.display_order = cat_idx
                cat.save()

                for item_spec in cat_spec['items']:
                    dish, _ = MenuItem.objects.get_or_create(
                        restaurant=rest,
                        category=cat,
                        name=item_spec['name'],
                        defaults={
                            'description': item_spec['desc'],
                            'base_price': item_spec['price'],
                            'dietary_type': item_spec['diet'],
                            'is_featured': item_spec['is_featured'],
                            'is_chef_special': item_spec.get('is_chef_special', False),
                            'preparation_time_minutes': item_spec['prep'],
                            'image': item_spec.get('image'),
                            'is_available': True,
                        }
                    )
                    dish.description = item_spec['desc']
                    dish.base_price = item_spec['price']
                    dish.dietary_type = item_spec['diet']
                    dish.is_featured = item_spec['is_featured']
                    dish.is_chef_special = item_spec.get('is_chef_special', False)
                    dish.preparation_time_minutes = item_spec['prep']
                    if item_spec.get('image'):
                        dish.image = item_spec['image']
                    dish.is_available = True
                    dish.save()

                    # Variants
                    for v_name, v_mod in item_spec.get('variants', []):
                        MenuVariant.objects.get_or_create(
                            item=dish,
                            name=v_name,
                            defaults={'price_modifier': v_mod}
                        )

                    # Addons
                    addons_list = item_spec.get('addons', [])
                    if addons_list:
                        grp, _ = AddOnGroup.objects.get_or_create(
                            item=dish,
                            name="Customizations & Extras",
                            defaults={'is_required': False, 'min_selections': 0, 'max_selections': 3}
                        )
                        for a_name, a_price in addons_list:
                            AddOn.objects.get_or_create(
                                group=grp,
                                name=a_name,
                                defaults={'price': a_price}
                            )

            created_restaurants.append(rest)

        # 5. Food Collections (Bengaluru Themes)
        collections_data = [
            ("Legendary Bengaluru Biryanis", "legendary-bengaluru-biryanis", "Aromatic slow-cooked Dum biryani, Andhra spiced chicken, and rich paneer preparations.", "Must Try"),
            ("Heritage Tiffins & Filter Kaapi", "heritage-tiffins-filter-kaapi", "Bengaluru's iconic buttery dosas, giant thatte idlis, and degree filter coffee.", "Heritage"),
            ("Late-Night Midnight Feasts", "late-night-midnight-feasts", "Open late across Bengaluru for nocturnal cravings, ghee rice combos, and shawarmas.", "Late Night"),
            ("Gourmet Burgers & Thick Shakes", "gourmet-burgers-thick-shakes", "Juicy brioche patties, loaded fries, and creamy Ferrero Rocher milkshakes.", "Trending"),
            ("Pure Veg & Heritage Flavors", "pure-veg-heritage-flavors", "100% pure vegetarian institutions serving traditional Karnataka and South Indian recipes.", "Pure Veg"),
            ("Ice Cream Sundaes & Desserts", "ice-cream-sundaes-desserts", "Home of Death By Chocolate, hot chocolate fudge, and ruby red velvet cupcakes.", "Indulgence"),
            ("Under 30 Minutes Express", "under-30-minutes-express", "Lightning fast doorstep delivery from neighborhood kitchens in Indiranagar & Koramangala.", "Fast Delivery"),
        ]

        for title, slug, subtitle, badge in collections_data:
            fc, _ = FoodCollection.objects.get_or_create(
                slug=slug,
                defaults={'title': title, 'subtitle': subtitle, 'badge_label': badge, 'is_active': True}
            )
            fc.title = title
            fc.subtitle = subtitle
            fc.badge_label = badge
            fc.save()
            # Attach matching restaurants
            if "biryani" in slug:
                fc.restaurants.set(Restaurant.objects.filter(slug__in=['meghana-foods', 'nagarjuna', 'empire-restaurant']))
            elif "tiffin" in slug or "veg" in slug:
                fc.restaurants.set(Restaurant.objects.filter(slug__in=['vidyarthi-bhavan', 'the-rameshwaram-cafe', 'ctr-shri-sagar']))
            elif "burger" in slug:
                fc.restaurants.set(Restaurant.objects.filter(slug__in=['truffles', 'toit-brewpub-kitchen']))
            elif "dessert" in slug:
                fc.restaurants.set(Restaurant.objects.filter(slug__in=['corner-house-ice-cream', 'glens-bakehouse', 'truffles']))
            elif "late" in slug:
                fc.restaurants.set(Restaurant.objects.filter(slug__in=['empire-restaurant', 'meghana-foods', 'the-rameshwaram-cafe']))
            else:
                fc.restaurants.set(Restaurant.objects.all()[:4])

        # 6. Coupons & Vouchers in INR
        coupons_data = [
            ("SAVOR20", "20% Off up to ₹150", Coupon.DiscountType.PERCENTAGE, Decimal('20.00'), Decimal('200.00'), Decimal('150.00')),
            ("FIRSTBITE", "Flat ₹100 Off First Order", Coupon.DiscountType.FIXED, Decimal('100.00'), Decimal('249.00'), None),
            ("WEEKEND15", "15% Off Weekend Indulgence", Coupon.DiscountType.PERCENTAGE, Decimal('15.00'), Decimal('350.00'), Decimal('200.00')),
            ("BLRFEAST", "Flat ₹75 Off Bengaluru Special", Coupon.DiscountType.FIXED, Decimal('75.00'), Decimal('299.00'), None),
        ]

        for code, title, dtype, dval, min_ord, cap in coupons_data:
            c, _ = Coupon.objects.get_or_create(
                code=code,
                defaults={
                    'title': title,
                    'discount_type': dtype,
                    'discount_value': dval,
                    'min_order_amount': min_ord,
                    'max_discount_cap': cap,
                    'valid_until': timezone.now() + datetime.timedelta(days=90),
                    'is_active': True,
                }
            )
            c.title = title
            c.discount_type = dtype
            c.discount_value = dval
            c.min_order_amount = min_ord
            c.max_discount_cap = cap
            c.is_active = True
            c.save()

        # 7. Authentic Customer Reviews tied to Verified Orders
        meghana = Restaurant.objects.get(slug='meghana-foods')
        vidyarthi = Restaurant.objects.get(slug='vidyarthi-bhavan')
        truffles = Restaurant.objects.get(slug='truffles')
        rameshwaram = Restaurant.objects.get(slug='the-rameshwaram-cafe')
        cornerhouse = Restaurant.objects.get(slug='corner-house-ice-cream')

        def create_review_order(cust, rest, dish_name, base_p):
            o = Order.objects.create(
                customer=cust,
                restaurant=rest,
                status=Order.Status.DELIVERED,
                recipient_name=cust.get_full_name() or cust.username,
                recipient_phone=cust.phone_number or "+91 98450 12345",
                delivery_street="12th Main Road, Indiranagar",
                delivery_city="Bengaluru",
                delivery_state="Karnataka",
                delivery_postal_code="560038",
                subtotal=base_p,
                packaging_charge=Decimal('15.00'),
                delivery_fee=Decimal('35.00'),
                tax_amount=Decimal('15.00'),
                discount_amount=Decimal('0.00'),
                final_total=base_p + Decimal('65.00'),
                estimated_delivery_time=timezone.now() - datetime.timedelta(days=2),
                actual_delivery_time=timezone.now() - datetime.timedelta(days=2)
            )
            OrderItem.objects.create(
                order=o,
                item_name_snapshot=dish_name,
                unit_price_snapshot=base_p,
                quantity=1,
                line_total_snapshot=base_p
            )
            Payment.objects.create(
                order=o,
                amount=o.final_total,
                payment_method=Payment.Method.MOCK_GATEWAY,
                status=Payment.Status.COMPLETED,
                transaction_reference=f"TXN_REV_{o.id}"
            )
            return o

        if not Review.objects.filter(restaurant=meghana).exists():
            ord_m = create_review_order(alice, meghana, "Meghana Special Chicken Biryani", Decimal('330.00'))
            Review.objects.create(
                restaurant=meghana,
                customer=alice,
                order=ord_m,
                rating=5,
                title="Best Biryani in Koramangala hands down!",
                comment="The Meghana Special Chicken Biryani is absolutely fiery and full of flavor. The boneless chicken pieces are succulent, and the salan has the authentic Andhra kick.",
                restaurant_reply="Dhanyavadagalu Alice! We take great pride in our slow-simmered Andhra spices."
            )

        if not Review.objects.filter(restaurant=vidyarthi).exists():
            ord_v = create_review_order(bob, vidyarthi, "Legendary Ghee Masala Dosa", Decimal('85.00'))
            Review.objects.create(
                restaurant=vidyarthi,
                customer=bob,
                order=ord_v,
                rating=5,
                title="Pure nostalgia and unbeatable golden crust!",
                comment="The Ghee Masala Dosa is crisp on the outside and wonderfully fluffy inside. Paired with their fresh coconut chutney, it's pure heaven.",
                restaurant_reply="Thank you Bob! Serving Basavanagudi with love since 1943."
            )

        if not Review.objects.filter(restaurant=rameshwaram).exists():
            ord_r = create_review_order(alice, rameshwaram, "Ghee Podi Thatte Idli", Decimal('90.00'))
            Review.objects.create(
                restaurant=rameshwaram,
                customer=alice,
                order=ord_r,
                rating=5,
                title="The Ghee Thatte Idli is otherworldly!",
                comment="Steamed to perfection and swimming in pure country ghee and karam podi. Super fast delivery in Indiranagar!"
            )

        if not Review.objects.filter(restaurant=cornerhouse).exists():
            ord_c = create_review_order(bob, cornerhouse, "Death By Chocolate (DBC)", Decimal('240.00'))
            Review.objects.create(
                restaurant=cornerhouse,
                customer=bob,
                order=ord_c,
                rating=5,
                title="DBC is eternal!",
                comment="Nothing compares to Corner House Death By Chocolate. Arrived well-packed with the hot fudge warm in a separate container."
            )

        # 8. Create a Demo Placed Order for Customer Alice
        sample_dish = MenuItem.objects.filter(restaurant=meghana).first()
        if sample_dish and not Order.objects.filter(customer=alice, status=Order.Status.PREPARING).exists():
            order = Order.objects.create(
                customer=alice,
                restaurant=meghana,
                status=Order.Status.PREPARING,
                recipient_name=alice.get_full_name() or alice.username,
                recipient_phone=alice.phone_number or "+91 98450 12345",
                delivery_street=alice_home.street_address,
                delivery_city="Bengaluru",
                delivery_state="Karnataka",
                delivery_postal_code="560038",
                subtotal=Decimal('330.00'),
                packaging_charge=Decimal('15.00'),
                delivery_fee=Decimal('35.00'),
                tax_amount=Decimal('16.50'),
                discount_amount=Decimal('66.00'),
                final_total=Decimal('330.50'),
                coupon_code_snapshot="SAVOR20",
                estimated_delivery_time=timezone.now() + datetime.timedelta(minutes=25)
            )

            item_obj = OrderItem.objects.create(
                order=order,
                item=sample_dish,
                item_name_snapshot=sample_dish.name,
                unit_price_snapshot=sample_dish.base_price,
                quantity=1,
                line_total_snapshot=sample_dish.base_price,
                special_instructions="Medium spicy, extra salan please."
            )

            Payment.objects.create(
                order=order,
                amount=order.final_total,
                payment_method=Payment.Method.MOCK_GATEWAY,
                status=Payment.Status.COMPLETED,
                transaction_reference="TXN_BLR_89218491"
            )

            DeliveryAssignment.objects.create(
                order=order,
                partner=sam,
                status=DeliveryAssignment.Status.ACCEPTED,
                claimed_at=timezone.now(),
                partner_fee=Decimal('45.00')
            )

            OrderStatusHistory.objects.create(
                order=order,
                old_status=Order.Status.PLACED,
                new_status=Order.Status.PREPARING,
                changed_by=chef_marco,
                notes="Order accepted by Chef Ramesh. Fragrant biryani on dum."
            )

        self.stdout.write(self.style.SUCCESS("Successfully seeded Bengaluru restaurants, iconic menus, INR pricing, and culinary media!"))
