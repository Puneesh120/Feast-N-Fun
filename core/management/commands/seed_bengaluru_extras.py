from decimal import Decimal
from django.core.management.base import BaseCommand
from restaurants.models import Cuisine, Restaurant
from menu.models import MenuCategory, MenuItem
from discovery.models import FoodCollection


class Command(BaseCommand):
    help = "Adds additional iconic Bengaluru restaurants and clean dishes to Feast N Fun."

    def handle(self, *args, **options):
        cuisines = {c.slug: c for c in Cuisine.objects.all()}

        def get_cuisine(name, slug):
            c, _ = Cuisine.objects.get_or_create(slug=slug, defaults={'name': name})
            return c

        c_south = cuisines.get('south-indian') or get_cuisine('South Indian', 'south-indian')
        c_veg = cuisines.get('pure-veg-heritage') or get_cuisine('Pure Veg Heritage', 'pure-veg-heritage')
        c_north = cuisines.get('north-indian-mughlai') or get_cuisine('North Indian & Mughlai', 'north-indian-mughlai')
        c_biryani = cuisines.get('biryani') or get_cuisine('Biryani', 'biryani')
        c_andhra = cuisines.get('andhra') or get_cuisine('Andhra', 'andhra')
        c_bakery = cuisines.get('bakery-cafe') or get_cuisine('Bakery & Cafe', 'bakery-cafe')
        c_dessert = cuisines.get('desserts-ice-cream') or get_cuisine('Desserts & Ice Cream', 'desserts-ice-cream')

        col_biryani = FoodCollection.objects.filter(slug='legendary-bengaluru-biryanis').first()
        col_tiffins = FoodCollection.objects.filter(slug='heritage-tiffins-filter-kaapi').first()
        col_desserts = FoodCollection.objects.filter(slug='ice-cream-sundaes-desserts').first()
        col_pureveg = FoodCollection.objects.filter(slug='pure-veg-heritage-flavors').first()
        col_express = FoodCollection.objects.filter(slug='under-30-minutes-express').first()

        restaurants_spec = [
            {
                'slug': 'mtr-mavalli-tiffin-rooms',
                'name': 'MTR - Mavalli Tiffin Rooms (1924)',
                'tagline': "Bengaluru's century-old Pure Veg culinary heritage at Lalbagh.",
                'description': 'Founded in 1924, inventor of Rava Idli and iconic ghee Masala Dosa.',
                'street_address': '14, Lalbagh Road, Mavalli, Bengaluru',
                'postal_code': '560004',
                'cover_image': 'restaurants/covers/vidyarthi.jpg',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'est_min': 20, 'est_max': 30,
                'min_order': Decimal('99.00'), 'delivery_fee': Decimal('25.00'), 'packaging': Decimal('15.00'),
                'rating': Decimal('4.90'), 'reviews': 3240, 'featured': True,
                'cuisines': [c_south, c_veg],
                'collections': [col_tiffins, col_pureveg, col_express],
                'categories': [
                    ('Heritage Breakfast & Tiffins', [
                        ('MTR Signature Rava Idli (2 pcs)', 'Steamed semolina idlis topped with roasted cashews and curry leaves, served with potato saagu.', Decimal('95.00'), 'VEG', 'dishes/idli.jpg', True, True),
                        ('Pure Ghee Masala Dosa', 'Golden crisp dosa roasted in pure Nandini ghee with spiced potato palya and red chutney.', Decimal('125.00'), 'VEG', 'dishes/dosa.jpg', True, True),
                        ('Chow Chow Bath (Khara & Kesari)', 'Classic Bengaluru sweet-and-savory combo of spicy Khara Bath and saffron Kesari Bath.', Decimal('110.00'), 'VEG', 'dishes/idli.jpg', False, False),
                        ('MTR Bisi Bele Bath', 'Traditional Karnataka spiced lentil rice simmered with ghee and served with boondi.', Decimal('135.00'), 'VEG', 'dishes/thali.jpg', True, False),
                    ]),
                    ('Beverages & Sweets', [
                        ('MTR Brass Tumbler Filter Coffee', 'Rich Chikmagalur decoction whipped with frothy farm milk.', Decimal('55.00'), 'VEG', 'dishes/coffee.jpg', True, False),
                        ('Badam Halwa (Pure Ghee)', 'Slow-cooked almond fudge infused with saffron strands.', Decimal('115.00'), 'VEG', 'dishes/dessert.jpg', False, False),
                    ]),
                ],
            },
            {
                'slug': 'brahmins-coffee-bar',
                'name': "Brahmin's Coffee Bar",
                'tagline': 'Basavanagudi Pure Veg icon famous for fluffy idli, crispy vada & chutney.',
                'description': 'Beloved Basavanagudi standing-only tiffin legend since 1965.',
                'street_address': 'Ranga Rao Road, Shankarapura, Basavanagudi, Bengaluru',
                'postal_code': '560004',
                'cover_image': 'restaurants/covers/ctr.jpg',
                'price_tier': Restaurant.PriceTier.AFFORDABLE,
                'est_min': 15, 'est_max': 25,
                'min_order': Decimal('60.00'), 'delivery_fee': Decimal('20.00'), 'packaging': Decimal('10.00'),
                'rating': Decimal('4.90'), 'reviews': 4120, 'featured': False,
                'cuisines': [c_south, c_veg],
                'collections': [col_tiffins, col_pureveg, col_express],
                'categories': [
                    ('Classic Tiffins & Kaapi', [
                        ('Idli Vada Dip Combo', 'Two pillowy steamed idlis and a crisp medu vada soaked in signature coconut chutney.', Decimal('70.00'), 'VEG', 'dishes/idli.jpg', True, True),
                        ('Crispy Medu Vada (2 pcs)', 'Golden-fried lentil doughnuts, crispy outside and airy inside.', Decimal('60.00'), 'VEG', 'dishes/idli.jpg', True, False),
                        ('Hot Khara Bath', 'Aromatic rava upma cooked with green chillies, curry leaves, and ghee.', Decimal('55.00'), 'VEG', 'dishes/dosa.jpg', False, False),
                        ('Saffron Kesari Bath', 'Melt-in-mouth pineapple & saffron semolina dessert.', Decimal('55.00'), 'VEG', 'dishes/dessert.jpg', False, False),
                        ('Strong Basavanagudi Filter Kaapi', 'Piping hot traditional South Indian filter coffee.', Decimal('35.00'), 'VEG', 'dishes/coffee.jpg', True, False),
                    ]),
                ],
            },
            {
                'slug': 'sri-udupi-park-indiranagar',
                'name': 'Sri Udupi Park',
                'tagline': 'Wholesome Pure Veg South & North Indian meals, dosas & veg biryanis.',
                'description': 'Clean, family-favorite Pure Veg restaurant serving Indiranagar and HAL.',
                'street_address': '100 Feet Road, Near CMH Road, Indiranagar, Bengaluru',
                'postal_code': '560038',
                'cover_image': 'restaurants/covers/rameshwaram.jpg',
                'price_tier': Restaurant.PriceTier.AFFORDABLE,
                'est_min': 20, 'est_max': 30,
                'min_order': Decimal('99.00'), 'delivery_fee': Decimal('25.00'), 'packaging': Decimal('15.00'),
                'rating': Decimal('4.60'), 'reviews': 1850, 'featured': False,
                'cuisines': [c_south, c_north, c_veg],
                'collections': [col_pureveg, col_express, col_tiffins],
                'categories': [
                    ('Pure Veg Meals & Biryanis', [
                        ('South Indian Full Veg Thali', 'Steamed rice, sambar, rasam, 2 puris, 2 curries, curd, papad, and payasam.', Decimal('195.00'), 'VEG', 'dishes/thali.jpg', True, True),
                        ('Veg Hyderabadi Dum Biryani', 'Fragrant basmati rice slow-cooked with paneer, vegetables, saffron, and mint raita.', Decimal('210.00'), 'VEG', 'dishes/biryani.jpg', True, False),
                        ('Paneer Butter Masala & Butter Naan', 'Rich tomato-cashew makhani gravy with two hot tandoori butter naans.', Decimal('245.00'), 'VEG', 'dishes/tandoori.jpg', True, False),
                    ]),
                    ('Dosas & Starters', [
                        ('Paper Masala Dosa', 'Extra-long crispy crepe folded with mildly spiced potato masala.', Decimal('115.00'), 'VEG', 'dishes/dosa.jpg', False, False),
                        ('Crispy Gobi Manchurian', 'Wok-tossed cauliflower florets in tangy garlic soy glaze.', Decimal('165.00'), 'VEG', 'dishes/tandoori.jpg', False, False),
                    ]),
                ],
            },
            {
                'slug': 'third-wave-coffee-church-street',
                'name': 'Third Wave Coffee',
                'tagline': 'Bengaluru artisanal coffee roasters, flaky croissants & pure veg desserts.',
                'description': 'Handcrafted specialty brews, baked viennoiserie, and gourmet cafe sandwiches.',
                'street_address': 'Church Street, Off MG Road, Bengaluru',
                'postal_code': '560001',
                'cover_image': 'restaurants/covers/glens.jpg',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'est_min': 20, 'est_max': 30,
                'min_order': Decimal('149.00'), 'delivery_fee': Decimal('30.00'), 'packaging': Decimal('15.00'),
                'rating': Decimal('4.75'), 'reviews': 1420, 'featured': False,
                'cuisines': [c_bakery, c_dessert, c_veg],
                'collections': [col_desserts, col_pureveg],
                'categories': [
                    ('Specialty Coffees & Mochas', [
                        ('Sea Salt Iced Mocha', 'Double espresso shaken with dark Belgian chocolate, milk, and flaky sea salt.', Decimal('235.00'), 'VEG', 'dishes/coffee.jpg', True, True),
                        ('Classic Cold Brew Tonic', '18-hour cold-steeped Chikmagalur Arabica over chilled citrus tonic.', Decimal('215.00'), 'VEG', 'dishes/coffee.jpg', False, False),
                    ]),
                    ('Bakery & Desserts', [
                        ('French Butter Almond Croissant', 'Twice-baked flaky croissant filled with almond frangipane.', Decimal('195.00'), 'VEG', 'dishes/almond_croissant.jpg', True, True),
                        ('Belgian Dark Chocolate Tart', 'Rich 54% dark chocolate ganache in a crisp cocoa tart shell.', Decimal('220.00'), 'VEG', 'dishes/dessert.jpg', True, False),
                        ('Pesto Focaccia Veg Melt', 'Warm rosemary focaccia stuffed with basil pesto, mozzarella, and roasted peppers.', Decimal('265.00'), 'VEG', 'dishes/pizza.jpg', False, False),
                    ]),
                ],
            },
            {
                'slug': 'shanmukha-biryani-jayanagar',
                'name': 'Shanmukha Restaurant',
                'tagline': 'Jayanagar favorite for fiery Andhra biryanis & hearty family meals.',
                'description': 'Authentic Andhra spice blends, boneless biryanis, and Guntur starters.',
                'street_address': '11th Main Road, 4th Block, Jayanagar, Bengaluru',
                'postal_code': '560011',
                'cover_image': 'restaurants/covers/nagarjuna.jpg',
                'price_tier': Restaurant.PriceTier.MODERATE,
                'est_min': 25, 'est_max': 40,
                'min_order': Decimal('149.00'), 'delivery_fee': Decimal('35.00'), 'packaging': Decimal('15.00'),
                'rating': Decimal('4.70'), 'reviews': 2190, 'featured': False,
                'cuisines': [c_andhra, c_biryani, c_north],
                'collections': [col_biryani],
                'categories': [
                    ('Andhra Biryanis & Meals', [
                        ('Shanmukha Special Chicken Biryani', 'Signature fiery boneless chicken masala layered with fragrant basmati rice & raita.', Decimal('325.00'), 'NON_VEG', 'dishes/biryani.jpg', True, True),
                        ('Natu Kodi Boneless Biryani', 'Country-spiced boneless chicken biryani cooked in traditional Andhra style.', Decimal('350.00'), 'NON_VEG', 'dishes/biryani.jpg', True, False),
                        ('Paneer Sholay Biryani', 'Char-grilled spiced paneer cubes folded over aromatic biryani rice.', Decimal('275.00'), 'VEG', 'dishes/biryani.jpg', False, False),
                        ('Andhra Veg Carrier Meal', 'Steamed rice, pappu, gongura pickle, rasam, curd, and two seasonal veg curries.', Decimal('245.00'), 'VEG', 'dishes/thali.jpg', False, False),
                    ]),
                    ('Andhra Starters', [
                        ('Guntur Chilli Chicken', 'Classic spicy pan-tossed chicken with green chillies and curry leaves.', Decimal('285.00'), 'NON_VEG', 'dishes/tandoori.jpg', True, False),
                    ]),
                ],
            },
        ]

        created_count = 0
        for spec in restaurants_spec:
            rest, created = Restaurant.objects.get_or_create(
                slug=spec['slug'],
                defaults={
                    'name': spec['name'],
                    'tagline': spec['tagline'],
                    'description': spec['description'],
                    'street_address': spec['street_address'],
                    'city': 'Bengaluru',
                    'state': 'Karnataka',
                    'postal_code': spec['postal_code'],
                    'cover_image': spec['cover_image'],
                    'price_tier': spec['price_tier'],
                    'estimated_delivery_min': spec['est_min'],
                    'estimated_delivery_max': spec['est_max'],
                    'minimum_order_amount': spec['min_order'],
                    'base_delivery_fee': spec['delivery_fee'],
                    'packaging_fee': spec['packaging'],
                    'is_active': True,
                    'is_accepting_orders': True,
                    'is_featured': spec['featured'],
                    'average_rating': spec['rating'],
                    'total_reviews': spec['reviews'],
                }
            )
            if created:
                created_count += 1
            for c in spec['cuisines']:
                if c:
                    rest.cuisines.add(c)
            for col in spec['collections']:
                if col:
                    col.restaurants.add(rest)

            for order_idx, (cat_name, items) in enumerate(spec['categories'], start=1):
                cat, _ = MenuCategory.objects.get_or_create(
                    restaurant=rest,
                    name=cat_name,
                    defaults={'display_order': order_idx, 'is_active': True}
                )
                for item_name, desc, price, diet, img, feat, spec_flag in items:
                    MenuItem.objects.get_or_create(
                        restaurant=rest,
                        category=cat,
                        name=item_name,
                        defaults={
                            'description': desc,
                            'base_price': price,
                            'dietary_type': diet,
                            'image': img,
                            'is_available': True,
                            'is_featured': feat,
                            'is_chef_special': spec_flag,
                            'preparation_time_minutes': 20,
                        }
                    )

        # Clean up empty duplicate collections with 0 restaurants
        empty_deleted, _ = FoodCollection.objects.filter(restaurants__isnull=True).delete()

        self.stdout.write(self.style.SUCCESS(
            f"Added {created_count} new Bengaluru restaurants (Total active: {Restaurant.objects.filter(is_active=True).count()}). Cleaned {empty_deleted} empty collections."
        ))
