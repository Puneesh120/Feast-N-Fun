import math
from urllib.parse import urlencode
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Exists, OuterRef
from restaurants.models import Restaurant, Cuisine
from menu.models import MenuItem, MenuCategory
from discovery.models import FoodCollection, SearchHistory
from promotions.models import Coupon
from reviews.models import Review, FavoriteRestaurant

BENGALURU_HUB_COORDS = {
    'indiranagar': (12.9784, 77.6408),
    'koramangala': (12.9352, 77.6245),
    'basavanagudi': (12.9406, 77.5738),
    'jayanagar': (12.9299, 77.5824),
    'mg road': (12.9756, 77.6066),
    'lavelle road': (12.9716, 77.5960),
    'whitefield': (12.9698, 77.7500),
    'hsr layout': (12.9121, 77.6446),
    'jp nagar': (12.9063, 77.5857),
    'bellandur': (12.9279, 77.6762),
    'electronic city': (12.8452, 77.6602),
    'malleshwaram': (13.0055, 77.5692),
}


def _resolve_hub_coords(location_str):
    loc = (location_str or '').lower()
    for key, coords in BENGALURU_HUB_COORDS.items():
        if key in loc:
            return coords
    return (12.9716, 77.5946)


def _haversine_km(lat1, lng1, lat2, lng2):
    if lat1 is None or lng1 is None or lat2 is None or lng2 is None:
        return 3.2
    r = 6371.0
    p1, p2 = math.radians(float(lat1)), math.radians(float(lat2))
    dp = math.radians(float(lat2) - float(lat1))
    dl = math.radians(float(lng2) - float(lng1))
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 1)


COLLECTION_DISH_KEYWORDS = {
    'legendary-bengaluru-biryanis': [
        'biryani', 'meal', 'thali', 'ghee rice', 'pulao', 'curry', 'parotta', 'kebab', 'mutton', 'chicken'
    ],
    'ice-cream-sundaes-desserts': [
        'chocolate', 'dbc', 'ice cream', 'sundae', 'cake', 'tart', 'pastry', 'brownie', 'tiramisu',
        'jamun', 'halwa', 'kesari', 'shake', 'mocha', 'croissant', 'fudge', 'vanilla', 'hot fudge'
    ],
    'heritage-tiffins-filter-kaapi': [
        'dosa', 'idli', 'vada', 'bath', 'pongal', 'coffee', 'kaapi', 'upma'
    ],
    'gourmet-burgers-thick-shakes': [
        'burger', 'shake', 'fries', 'frites', 'sliders', 'wings', 'cola'
    ],
}


def _build_keyword_q(keywords):
    q_obj = Q()
    for kw in keywords:
        q_obj |= Q(name__icontains=kw) | Q(category__name__icontains=kw) | Q(description__icontains=kw)
    return q_obj


def _attach_card_badges(restaurants_list, user):
    """Attach Swiggy/Zomato-style offer ribbons and user favorite state to restaurant cards."""
    active_coupons = list(Coupon.objects.filter(is_active=True).order_by('-discount_value'))
    platform_offer = next((c for c in active_coupons if c.restaurant_id is None), None)
    rest_offers = {}
    for c in active_coupons:
        if c.restaurant_id and c.restaurant_id not in rest_offers:
            rest_offers[c.restaurant_id] = c

    fav_ids = set()
    if user and user.is_authenticated:
        fav_ids = set(FavoriteRestaurant.objects.filter(user=user).values_list('restaurant_id', flat=True))

    def _fmt_coupon(c):
        if not c:
            return ""
        if c.discount_type == Coupon.DiscountType.PERCENTAGE:
            return f"{int(c.discount_value)}% OFF • {c.code}"
        return f"FLAT ₹{int(c.discount_value)} OFF • {c.code}"

    default_label = _fmt_coupon(platform_offer)
    for rest in restaurants_list:
        coupon = rest_offers.get(rest.id) or platform_offer
        rest.offer_badge = _fmt_coupon(coupon) or default_label
        rest.is_favorited = (rest.id in fav_ids)


@login_required
def landing_view(request):
    """
    Feast N Fun Homepage / Discovery Landing View — shows all active restaurants, collections, and trending dishes.
    """
    collections = FoodCollection.objects.filter(is_active=True, restaurants__isnull=False).distinct()
    featured_restaurants = list(Restaurant.objects.filter(is_active=True).prefetch_related('cuisines').order_by('-is_featured', '-average_rating', 'name'))
    _attach_card_badges(featured_restaurants, request.user)
    cuisines = Cuisine.objects.all()
    trending_dishes = MenuItem.objects.filter(is_featured=True, is_available=True).select_related('restaurant', 'category')
    active_promos = Coupon.objects.filter(is_active=True)

    # Swiggy-style circular dish logo carousel for landing page
    quick_food_items = [
        {'label': 'Biryani', 'image': '/media/dishes/biryani.jpg', 'query': 'Biryani'},
        {'label': 'Burger', 'image': '/media/dishes/burger.jpg', 'query': 'Burger'},
        {'label': 'Masala Dosa', 'image': '/media/dishes/dosa.jpg', 'query': 'Dosa'},
        {'label': 'Pizza', 'image': '/media/dishes/pizza.jpg', 'query': 'Pizza'},
        {'label': 'Idli & Vada', 'image': '/media/dishes/idli.jpg', 'query': 'Idli'},
        {'label': 'Kebabs', 'image': '/media/dishes/tandoori.jpg', 'query': 'Chicken'},
        {'label': 'Meals & Thali', 'image': '/media/dishes/thali.jpg', 'query': 'Meals'},
        {'label': 'Desserts', 'image': '/media/dishes/dessert.jpg', 'query': 'Chocolate'},
        {'label': 'Coffee & Shakes', 'image': '/media/dishes/coffee.jpg', 'query': 'Coffee'},
        {'label': 'Pasta', 'image': '/media/dishes/pasta.jpg', 'query': 'Pasta'},
        {'label': 'Croissants', 'image': '/media/dishes/almond_croissant.jpg', 'query': 'Croissant'},
        {'label': 'Ramen', 'image': '/media/dishes/tori_paitan.jpg', 'query': 'Ramen'},
    ]

    # Recently viewed restaurants from session
    recent_ids = request.session.get('recently_viewed_restaurants', [])
    recently_viewed = []
    if recent_ids:
        by_id = {r.id: r for r in Restaurant.objects.filter(id__in=recent_ids, is_active=True).prefetch_related('cuisines')}
        recently_viewed = [by_id[rid] for rid in recent_ids if rid in by_id]

    recent_searches = []
    if request.user.is_authenticated:
        recent_searches = list(
            SearchHistory.objects.filter(user=request.user).values_list('query_text', flat=True).distinct()[:6]
        )

    context = {
        'collections': collections,
        'featured_restaurants': featured_restaurants,
        'cuisines': cuisines,
        'trending_dishes': trending_dishes,
        'active_promos': active_promos,
        'quick_food_items': quick_food_items,
        'recently_viewed': recently_viewed,
        'recent_searches': recent_searches,
    }
    return render(request, 'discovery/landing.html', context)


@login_required
def restaurant_list_view(request):
    """
    Full Bengaluru Restaurant Discovery with Strict Section Priority,
    Dietary Isolation (zero Veg/Non-Veg mismatch), and Rolling Dish Strips.
    """
    non_veg_subquery = MenuItem.objects.filter(
        restaurant=OuterRef('pk'),
        is_available=True,
        dietary_type__in=[MenuItem.DietaryType.NON_VEG, MenuItem.DietaryType.EGG],
    )
    queryset = Restaurant.objects.filter(is_active=True).annotate(
        has_non_veg=Exists(non_veg_subquery)
    ).prefetch_related('cuisines', 'menu_items__category')

    query = request.GET.get('q', '').strip()
    cuisine_slug = request.GET.get('cuisine', '').strip()
    collection_slug = request.GET.get('collection', '').strip()
    dietary = request.GET.get('dietary', '').strip().upper()
    price_tier = request.GET.get('price_tier', '').strip()
    fast_only = request.GET.get('fast', '').strip() == '1'
    rating_min = request.GET.get('rating_min', '').strip()
    offers_only = request.GET.get('offers', '').strip() == '1'
    sort = request.GET.get('sort', 'relevance').strip()

    if query:
        queryset = queryset.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(cuisines__name__icontains=query) |
            Q(menu_items__name__icontains=query) |
            Q(menu_items__category__name__icontains=query)
        ).distinct()

        user = request.user if request.user.is_authenticated else None
        SearchHistory.objects.create(
            user=user,
            session_key=request.session.session_key or '',
            query_text=query,
            results_count=queryset.count()
        )

    if cuisine_slug:
        queryset = queryset.filter(cuisines__slug=cuisine_slug)

    if collection_slug:
        queryset = queryset.filter(curated_collections__slug=collection_slug)

    if price_tier:
        queryset = queryset.filter(price_tier=price_tier)

    if fast_only:
        queryset = queryset.filter(estimated_delivery_max__lte=35)

    if rating_min:
        try:
            queryset = queryset.filter(average_rating__gte=float(rating_min))
        except ValueError:
            pass

    if offers_only:
        if not Coupon.objects.filter(is_active=True, restaurant__isnull=True).exists():
            queryset = queryset.filter(exclusive_coupons__is_active=True).distinct()

    # STRICT Dietary Section Rules: zero mismatch!
    if dietary == 'VEG':
        # Only 100% Pure Veg kitchens (exclude kitchens serving Non-Veg or Egg)
        queryset = queryset.filter(
            menu_items__dietary_type__in=[MenuItem.DietaryType.VEG, MenuItem.DietaryType.VEGAN],
            menu_items__is_available=True,
            has_non_veg=False,
        ).distinct()
    elif dietary == 'NON_VEG':
        queryset = queryset.filter(
            menu_items__dietary_type=MenuItem.DietaryType.NON_VEG,
            menu_items__is_available=True,
        ).distinct()

    # Sorting with section priority
    if sort == 'rating':
        queryset = queryset.order_by('-average_rating', '-total_reviews')
    elif sort == 'prep_time':
        queryset = queryset.order_by('estimated_delivery_min', '-average_rating')
    elif sort == 'reviews':
        queryset = queryset.order_by('-total_reviews', '-average_rating')
    elif sort == 'name':
        queryset = queryset.order_by('name')
    else:
        queryset = queryset.order_by('has_non_veg', '-is_featured', '-average_rating') if dietary == 'VEG' else queryset.order_by('-is_featured', '-average_rating')

    restaurants_list = list(queryset)
    _attach_card_badges(restaurants_list, request.user)
    user_loc = request.session.get('customer_location') or request.COOKIES.get('savorly_location') or 'Indiranagar, Bengaluru'
    u_lat, u_lng = _resolve_hub_coords(user_loc)

    # Build strict rolling dishes strip per restaurant + compute Haversine distance
    section_keywords = COLLECTION_DISH_KEYWORDS.get(collection_slug, [])
    for rest in restaurants_list:
        rest.is_pure_veg = not rest.has_non_veg
        rest.distance_km = _haversine_km(u_lat, u_lng, rest.latitude, rest.longitude)
        dishes_qs = rest.menu_items.filter(is_available=True).select_related('category')

        if dietary == 'VEG':
            dishes_qs = dishes_qs.filter(dietary_type__in=[MenuItem.DietaryType.VEG, MenuItem.DietaryType.VEGAN])
        elif dietary == 'NON_VEG':
            dishes_qs = dishes_qs.filter(dietary_type=MenuItem.DietaryType.NON_VEG)

        if query:
            matching_q = dishes_qs.filter(
                Q(name__icontains=query) | Q(category__name__icontains=query) | Q(description__icontains=query)
            )
            if matching_q.exists():
                dishes_qs = matching_q

        if section_keywords:
            matching_sec = dishes_qs.filter(_build_keyword_q(section_keywords))
            if matching_sec.exists():
                dishes_qs = matching_sec

        rest.rolling_dishes = list(dishes_qs.order_by('-is_chef_special', '-is_featured', 'base_price'))

    if sort == 'nearest':
        restaurants_list.sort(key=lambda r: (r.distance_km, -float(r.average_rating)))

    # Build preserved query suffix for links into restaurant_detail
    detail_params = {}
    if dietary in ('VEG', 'NON_VEG'):
        detail_params['dietary'] = dietary
    if query:
        detail_params['menu_q'] = query
    if collection_slug:
        detail_params['collection'] = collection_slug
    detail_query_string = f"?{urlencode(detail_params)}" if detail_params else ""

    active_collection = FoodCollection.objects.filter(slug=collection_slug).first() if collection_slug else None
    cuisines = Cuisine.objects.filter(restaurants__is_active=True).distinct()
    collections = FoodCollection.objects.filter(is_active=True, restaurants__isnull=False).distinct()

    context = {
        'restaurants': restaurants_list,
        'cuisines': cuisines,
        'collections': collections,
        'active_collection': active_collection,
        'selected_query': query,
        'selected_cuisine': cuisine_slug,
        'selected_collection': collection_slug,
        'selected_dietary': dietary,
        'selected_price_tier': price_tier,
        'selected_fast': fast_only,
        'selected_rating_min': rating_min,
        'selected_offers': offers_only,
        'selected_sort': sort,
        'total_count': len(restaurants_list),
        'detail_query_string': detail_query_string,
    }
    return render(request, 'discovery/restaurant_list.html', context)


@login_required
def restaurant_detail_view(request, slug):
    """
    Restaurant Menu & Details View with Strict Server-Side Section & Dietary Filtering
    """
    restaurant = get_object_or_404(
        Restaurant.objects.prefetch_related('cuisines', 'hours'),
        slug=slug,
        is_active=True
    )

    menu_search = request.GET.get('menu_q', '').strip()
    dietary_filter = request.GET.get('dietary', '').strip().upper()
    collection_slug = request.GET.get('collection', '').strip()

    is_pure_veg_kitchen = not restaurant.menu_items.filter(
        is_available=True,
        dietary_type__in=[MenuItem.DietaryType.NON_VEG, MenuItem.DietaryType.EGG]
    ).exists()

    raw_categories = restaurant.menu_categories.filter(is_active=True).prefetch_related(
        'items__variants',
        'items__addon_groups__addons'
    )

    section_keywords = COLLECTION_DISH_KEYWORDS.get(collection_slug, [])
    filtered_categories = []

    for cat in raw_categories:
        items_qs = cat.items.filter(is_available=True).prefetch_related('variants', 'addon_groups__addons')

        if dietary_filter == 'VEG':
            items_qs = items_qs.filter(dietary_type__in=[MenuItem.DietaryType.VEG, MenuItem.DietaryType.VEGAN])
        elif dietary_filter == 'NON_VEG':
            items_qs = items_qs.filter(dietary_type=MenuItem.DietaryType.NON_VEG)

        if menu_search:
            items_qs = items_qs.filter(
                Q(name__icontains=menu_search) | Q(description__icontains=menu_search)
            )

        if section_keywords:
            items_qs = items_qs.filter(_build_keyword_q(section_keywords))

        items_list = list(items_qs.order_by('-is_chef_special', '-is_featured', 'name'))
        if items_list:
            cat.filtered_items = items_list
            filtered_categories.append(cat)

    reviews = restaurant.reviews.filter(
        moderation_status=Review.ModerationStatus.APPROVED
    ).select_related('customer').order_by('-created_at')[:10]

    coupons = Coupon.objects.filter(
        Q(restaurant=restaurant) | Q(restaurant__isnull=True),
        is_active=True
    )

    active_collection = FoodCollection.objects.filter(slug=collection_slug).first() if collection_slug else None

    # Track recently viewed restaurant in session
    recent_ids = [rid for rid in request.session.get('recently_viewed_restaurants', []) if rid != restaurant.id]
    recent_ids.insert(0, restaurant.id)
    request.session['recently_viewed_restaurants'] = recent_ids[:6]

    # Map current cart item quantities per dish so menu displays live -/+ steppers
    from cart.models import Cart
    from cart.services import CartService
    cart = None
    if request.user.is_authenticated:
        cart = Cart.objects.filter(user=request.user).prefetch_related('items__item', 'items__variant').first()
    elif request.session.session_key:
        cart = Cart.objects.filter(session_key=request.session.session_key, user__isnull=True).prefetch_related('items__item', 'items__variant').first()

    cart_item_map = {}
    sidebar_cart_items = []
    sidebar_cart_totals = None
    if cart and cart.restaurant_id == restaurant.id:
        sidebar_cart_items = list(cart.items.all())
        sidebar_cart_totals = CartService.calculate_totals(cart)
        for ci in sidebar_cart_items:
            if ci.item_id not in cart_item_map:
                cart_item_map[ci.item_id] = {'qty': 0, 'cart_item_id': ci.id}
            cart_item_map[ci.item_id]['qty'] += ci.quantity

    for cat in filtered_categories:
        for item in cat.filtered_items:
            info = cart_item_map.get(item.id)
            item.cart_qty = info['qty'] if info else 0
            item.cart_item_id = info['cart_item_id'] if info else None

    is_favorited = False
    if request.user.is_authenticated:
        is_favorited = FavoriteRestaurant.objects.filter(user=request.user, restaurant=restaurant).exists()

    context = {
        'restaurant': restaurant,
        'is_pure_veg_kitchen': is_pure_veg_kitchen,
        'categories': filtered_categories,
        'reviews': reviews,
        'coupons': coupons,
        'menu_search': menu_search,
        'dietary_filter': dietary_filter or 'ALL',
        'collection_slug': collection_slug,
        'active_collection': active_collection,
        'cart_item_map': cart_item_map,
        'sidebar_cart_items': sidebar_cart_items,
        'sidebar_cart_totals': sidebar_cart_totals,
        'is_favorited': is_favorited,
    }
    return render(request, 'discovery/restaurant_detail.html', context)
