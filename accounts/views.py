from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q

from accounts.models import User, CustomerProfile, DeliveryPartnerProfile, SavedAddress
from restaurants.models import Restaurant
from reviews.models import FavoriteRestaurant


def login_view(request):
    if request.user.is_authenticated:
        return redirect('landing')

    next_url = request.GET.get('next', '')

    if request.method == 'POST':
        identifier = request.POST.get('identifier', '').strip()
        password = request.POST.get('password', '').strip()

        # Allow sign-in by username OR email
        user_candidate = User.objects.filter(Q(username__iexact=identifier) | Q(email__iexact=identifier)).first()
        user = None
        if user_candidate:
            user = authenticate(request, username=user_candidate.username, password=password)

        if user:
            login(request, user)
            messages.success(request, f"Welcome back, {user.first_name or user.username}!")

            if next_url and next_url != '/':
                return redirect(next_url)

            # Redirect according to role
            if user.is_restaurant_staff():
                return redirect('restaurant_portal_dashboard')
            elif user.is_delivery_partner():
                return redirect('delivery_portal_dashboard')
            elif user.is_admin_role():
                return redirect('admin_portal_dashboard')
            return redirect('landing')
        else:
            messages.error(request, "Invalid username/email or password.")

    return render(request, 'accounts/login.html', {'next_url': next_url})


def logout_view(request):
    logout(request)
    messages.info(request, "You have been logged out of Feast N Fun.")
    return redirect('landing')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('landing')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        phone_number = request.POST.get('phone_number', '').strip()
        requested_role = request.POST.get('role', User.Role.CUSTOMER).strip()
        allowed_public_roles = {User.Role.CUSTOMER, User.Role.DELIVERY_PARTNER}
        if requested_role not in allowed_public_roles:
            messages.error(request, "Public signup is only allowed for Customer or Delivery Partner accounts.")
            return render(request, 'accounts/register.html')
        role = requested_role

        if User.objects.filter(username__iexact=username).exists():
            messages.error(request, "Username is already taken.")
            return render(request, 'accounts/register.html')

        if User.objects.filter(email__iexact=email).exists():
            messages.error(request, "An account with this email already exists.")
            return render(request, 'accounts/register.html')

        if len(password) < 6:
            messages.error(request, "Password must be at least 6 characters.")
            return render(request, 'accounts/register.html')

        # Create user
        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=first_name,
            last_name=last_name,
            phone_number=phone_number,
            role=role,
        )

        # Profile attachment
        if role == User.Role.CUSTOMER:
            CustomerProfile.objects.create(user=user)
        elif role == User.Role.DELIVERY_PARTNER:
            vehicle_type = request.POST.get('vehicle_type', DeliveryPartnerProfile.VehicleType.SCOOTER)
            license_num = request.POST.get('license_number', '')
            DeliveryPartnerProfile.objects.create(
                user=user,
                vehicle_type=vehicle_type,
                license_number=license_num,
                is_approved=False,  # Requires Platform Admin verification before claiming deliveries
                is_available=False
            )

        login(request, user)
        if role == User.Role.DELIVERY_PARTNER:
            messages.info(request, "Account created! An administrator will verify your license details before you can claim runs.")
            return redirect('delivery_portal_dashboard')

        messages.success(request, f"Welcome to Feast N Fun, {user.first_name or user.username}!")
        return redirect('landing')

    return render(request, 'accounts/register.html')


@login_required
def profile_view(request):
    user = request.user
    addresses = user.saved_addresses.all()
    favorites = FavoriteRestaurant.objects.filter(user=user).select_related('restaurant')

    if request.method == 'POST' and 'update_profile' in request.POST:
        user.first_name = request.POST.get('first_name', user.first_name).strip()
        user.last_name = request.POST.get('last_name', user.last_name).strip()
        user.phone_number = request.POST.get('phone_number', user.phone_number).strip()
        user.save()

        if hasattr(user, 'customer_profile'):
            user.customer_profile.dietary_preferences = request.POST.get('dietary_preferences', '').strip()
            user.customer_profile.save()

        messages.success(request, "Profile updated successfully.")
        return redirect('customer_profile')

    context = {
        'addresses': addresses,
        'favorites': favorites,
    }
    return render(request, 'accounts/profile.html', context)


@login_required
def add_address_view(request):
    if request.method == 'POST':
        label = request.POST.get('label', SavedAddress.Label.HOME)
        recipient_name = request.POST.get('recipient_name')
        phone_number = request.POST.get('phone_number')
        street = request.POST.get('street_address')
        landmark = request.POST.get('landmark', '')
        city = request.POST.get('city', 'Bengaluru')
        postal_code = request.POST.get('postal_code')
        instructions = request.POST.get('delivery_instructions', '')
        is_default = request.POST.get('is_default') == 'on'

        SavedAddress.objects.create(
            user=request.user,
            label=label,
            recipient_name=recipient_name,
            phone_number=phone_number,
            street_address=street,
            landmark=landmark,
            city=city,
            postal_code=postal_code,
            delivery_instructions=instructions,
            is_default=is_default
        )
        messages.success(request, "Delivery address saved.")
    return redirect('customer_profile')


@login_required
def delete_address_view(request, address_id):
    if request.method == 'POST':
        address = get_object_or_404(SavedAddress, id=address_id, user=request.user)
        address.delete()
        messages.info(request, "Address removed.")
    return redirect('customer_profile')


@login_required
def toggle_favorite_view(request, restaurant_id):
    restaurant = get_object_or_404(Restaurant, id=restaurant_id)
    fav = FavoriteRestaurant.objects.filter(user=request.user, restaurant=restaurant).first()
    if fav:
        fav.delete()
        messages.info(request, f"Removed '{restaurant.name}' from your saved favorites.")
    else:
        FavoriteRestaurant.objects.create(user=request.user, restaurant=restaurant)
        messages.success(request, f"Saved '{restaurant.name}' to your favorites.")

    referer = request.META.get('HTTP_REFERER')
    if referer:
        return redirect(referer)
    return redirect('restaurant_detail', slug=restaurant.slug)
