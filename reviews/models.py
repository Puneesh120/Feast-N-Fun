from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel
from accounts.models import User
from restaurants.models import Restaurant
from orders.models import Order


class Review(TimeStampedModel):
    class ModerationStatus(models.TextChoices):
        APPROVED = 'APPROVED', 'Approved & Visible'
        PENDING = 'PENDING', 'Pending Moderation'
        FLAGGED = 'FLAGGED', 'Flagged for Review'
        REJECTED = 'REJECTED', 'Rejected'

    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews_written')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='reviews')
    order = models.OneToOneField(Order, on_delete=models.CASCADE, related_name='review', help_text="Verified purchase order link")
    
    rating = models.PositiveSmallIntegerField(choices=[(i, f"{i} Stars") for i in range(1, 6)], default=5)
    title = models.CharField(max_length=120, blank=True)
    comment = models.TextField()
    moderation_status = models.CharField(max_length=20, choices=ModerationStatus.choices, default=ModerationStatus.APPROVED)
    
    # Restaurant response
    restaurant_reply = models.TextField(blank=True)
    restaurant_replied_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update restaurant average rating
        self.update_restaurant_rating_summary()

    def update_restaurant_rating_summary(self):
        approved_reviews = self.restaurant.reviews.filter(moderation_status=self.ModerationStatus.APPROVED)
        total = approved_reviews.count()
        if total > 0:
            avg = approved_reviews.aggregate(models.Avg('rating'))['rating__avg'] or 5.0
            self.restaurant.average_rating = round(avg, 2)
            self.restaurant.total_reviews = total
            self.restaurant.save(update_fields=['average_rating', 'total_reviews'])

    def __str__(self):
        return f"{self.rating}★ for {self.restaurant.name} by {self.customer.username}"


class FavoriteRestaurant(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorite_restaurants')
    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name='favorited_by')

    class Meta:
        unique_together = ('user', 'restaurant')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} favorited {self.restaurant.name}"
