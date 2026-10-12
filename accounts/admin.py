from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from accounts.models import User, CustomerProfile, DeliveryPartnerProfile, SavedAddress


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'phone_number', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    fieldsets = UserAdmin.fieldsets + (
        ('Platform Details', {'fields': ('role', 'phone_number', 'avatar')}),
    )


@admin.register(CustomerProfile)
class CustomerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'dietary_preferences', 'notify_by_email')


@admin.register(DeliveryPartnerProfile)
class DeliveryPartnerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'vehicle_type', 'is_approved', 'is_available', 'total_deliveries', 'rating')
    list_filter = ('vehicle_type', 'is_approved', 'is_available')


@admin.register(SavedAddress)
class SavedAddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'recipient_name', 'street_address', 'city', 'is_default')
    list_filter = ('label', 'city', 'is_default')
