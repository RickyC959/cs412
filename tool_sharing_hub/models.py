from django.db import models
from phonenumber_field.modelfields import PhoneNumberField
from django.core.validators import MaxValueValidator, MinValueValidator
# Create your models here.

class Member(models.Model):
    first_name = models.TextField(blank=True)
    last_name = models.TextField(blank=True)
    email = models.TextField(blank=True)
    neighborhood = models.TextField(blank=True)
    phone_number = PhoneNumberField(blank=True)
    join_date = models.DateTimeField(auto_now=True)
    profile_image_url = models.URLField(blank=True)
    
    
    def __str__(self):
        return f'{self.firstname} {self.last_name}, {self.join_date}'

class Tool(models.Model):
    class Category(models.TextChoices):
        POWER_TOOLS = "power tools", "Power Tools"
        HAND_TOOL = "hand tool", "Hand Tool"
        GARDENING = "gardening", "Gardening"
        AUTOMOTIVE = "automotive", "Automotive"
        CLEANING = "cleaning", "Cleaning"
        OTHER = "other", "Other"

    class Condition(models.TextChoices):
        NEW = "new", "New"
        GOOD = "good", "Good"
        FAIR = "fair", "Fair"

    owner = models.ForeignKey(Member, on_delete=models.CASCADE)
    name = models.TextField(blank=True)
    description = models.TextField(blank=True)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
    )
    condition = models.CharField(
        max_length=10,
        choices=Condition.choices,
        default=Condition.GOOD,
    )
    daily_rate = models.FloatField(default= 0.0)
    image = models.ImageField(blank = True)
    is_available = models.BooleanField(default=True)

    def __self__(self):
        return f'Owner: {self.owner} Tool:{self.name} Availability: {self.is_available}'
'''tool (fk to Tool)
borrower (fk to Member)
start_date (date)
end_date (date)
status (choice of: “pending”, “approved”, “active”, “returned”, “cancelled”)
total_price (number)
'''
class Rental(models.Model):
    tool = models.ForeignKey(Tool, on_delete=models.CASCADE)
    borrower = models.ForeignKey(Member, on_delete=models.CASCADE)
    start_date = models.DateTimeField(auto_now=True)
    end_date = models.DateTimeField()
    class Status(models.TextChoices):
            AVAILABLE = "Available", "available"
            PENDING = "Pending", "pending"
            APPROVED = "approved", "Approved"
            ACTIVE = "active", "Active"
            RETURNED = "returned", "Returned"
            CANCELLED = "cancelled", "Cancelled"
    status = models.CharField(
            max_length=20,
            choices=Status.choices,
            default=Status.AVAILABLE,
        )
    total_price = models.FloatField(default=0.0)

'''Rental (fk to Rental)
Reviewer (fk to Member)
Rating ( num 1-5)
comment (text)
date_posted (date)
'''
class Review(models.Model):
    rental = models.ForeignKey(Rental, on_delete=models.CASCADE)
    reviewer = models.ForeignKey(Member, on_delete=models.CASCADE)
    rating = models.IntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    comment = models.TextField(blank=True)
    date_posted = models.DateTimeField(auto_now=True)
