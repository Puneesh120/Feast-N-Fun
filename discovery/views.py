from django.shortcuts import render, get_object_or_404
from django.db.models import Q
from restaurants.models import Restaurant, Cuisine
from menu.models import MenuItem, MenuCategory
from discovery.models import FoodCollection, SearchHistory
from promotions.models import Coupon
from reviews.models import Review


def landing_view(request):
    """
    Savorly Homepage / Discovery Landing View
    """
    collections = FoodCollection.objects.filter(is_active=True).prefetch_related('restaurants')[:6]
    featured_restaurants = Restaurant.objects.filter(is_active=True, is_featured=True).prefetch_related('cuisines')[:6]
    cuisines = Cuisine.objects.all()[:8]
    trending_dishes = MenuItem.objects.filter(is_featured=True, is_available=True).select_related('restaurant', 'category')[:6]
    active_promos = Coupon.objects.filter(is_active=True)[:3]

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
    Full Restaurant Discovery with Search, Filtering, and Sorting
    """
    queryset = Restaurant.objects.filter(is_active=True).prefetch_related('cuisines')

    query = request.GET.get('q', '').strip()
    cuisine_slug = request.GET.get('cuisine', '').strip()
    collection_slug = request.GET.get('collection', '').strip()
    dietary = request.GET.get('dietary', '').strip()
    price_tier = request.GET.get('price_tier', '').strip()
    sort = request.GET.get('sort', 'relevance').strip()

    if query:
        queryset = queryset.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query) |
            Q(cuisines__name__icontains=query) |
            Q(menu_items__name__icontains=query)
        ).distinct()

        # Save to search history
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

    if dietary:
        queryset = queryset.filter(menu_items__dietary_type=dietary, menu_items__is_available=True).distinct()

    # Sorting
    if sort == 'rating':
        queryset = queryset.order_by('-average_rating')
    elif sort == 'prep_time':
        queryset = queryset.order_by('estimated_delivery_min')
    elif sort == 'reviews':
        queryset = queryset.order_by('-total_reviews')
    elif sort == 'name':
        queryset = queryset.order_by('name')
    else:
        queryset = queryset.order_by('-is_featured', '-average_rating')

    cuisines = Cuisine.objects.all()
    collections = FoodCollection.objects.filter(is_active=True)

    context = {
        'restaurants': queryset,
        'cuisines': cuisines,
        'collections': collections,
        'selected_query': query,
        'selected_cuisine': cuisine_slug,
        'selected_collection': collection_slug,
        'selected_dietary': dietary,
        'selected_price_tier': price_tier,
        'selected_sort': sort,
        'total_count': queryset.count(),
    }
    return render(request, 'discovery/restaurant_list.html', context)


def restaurant_detail_view(request, slug):
    """
    Restaurant Menu & Details View
    """
    restaurant = get_object_or_404(
        Restaurant.objects.prefetch_related('cuisines', 'hours'),
        slug=slug,
        is_active=True
    )

    categories = restaurant.menu_categories.filter(is_active=True).prefetch_related(
        'items__variants',
        'items__addon_groups__addons'
    )

    # In-menu search or dietary filtering
    menu_search = request.GET.get('menu_q', '').strip()
    dietary_filter = request.GET.get('dietary', '').strip()

    reviews = restaurant.reviews.filter(
        moderation_status=Review.ModerationStatus.APPROVED
    ).select_related('customer').order_by('-created_at')[:10]

    coupons = Coupon.objects.filter(
        Q(restaurant=restaurant) | Q(restaurant__isnull=True),
        is_active=True
    )

    context = {
        'restaurant': restaurant,
        'categories': categories,
        'reviews': reviews,
        'coupons': coupons,
        'menu_search': menu_search,
        'dietary_filter': dietary_filter,
    }
    return render(request, 'discovery/restaurant_detail.html', context)
