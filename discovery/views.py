from urllib.parse import urlencode
from django.shortcuts import render, get_object_or_404
from django.db.models import Q, Exists, OuterRef
from restaurants.models import Restaurant, Cuisine
from menu.models import MenuItem, MenuCategory
from discovery.models import FoodCollection, SearchHistory
from promotions.models import Coupon
from reviews.models import Review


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


def landing_view(request):
    """
    Feast N Fun Homepage / Discovery Landing View — shows all active restaurants, collections, and trending dishes.
    """
    collections = FoodCollection.objects.filter(is_active=True, restaurants__isnull=False).distinct()
    featured_restaurants = Restaurant.objects.filter(is_active=True).prefetch_related('cuisines').order_by('-is_featured', '-average_rating', 'name')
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

    context = {
        'collections': collections,
        'featured_restaurants': featured_restaurants,
        'cuisines': cuisines,
        'trending_dishes': trending_dishes,
        'active_promos': active_promos,
        'quick_food_items': quick_food_items,
    }
    return render(request, 'discovery/landing.html', context)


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

    # Build strict rolling dishes strip per restaurant matching active section/filter
    section_keywords = COLLECTION_DISH_KEYWORDS.get(collection_slug, [])
    for rest in restaurants_list:
        rest.is_pure_veg = not rest.has_non_veg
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
        'selected_sort': sort,
        'total_count': len(restaurants_list),
        'detail_query_string': detail_query_string,
    }
    return render(request, 'discovery/restaurant_list.html', context)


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
    }
    return render(request, 'discovery/restaurant_detail.html', context)
