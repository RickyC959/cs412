# File: project/models.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: data models for NeighborTool Hub (Member, Tool, Rental, Review).

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse


class Member(models.Model):
    '''Represents a community member who can list and borrow tools '''

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="member",
    )
    first_name = models.TextField(blank=True)
    last_name = models.TextField(blank=True)
    email = models.TextField(blank=True)
    neighborhood = models.TextField(blank=True)
    phone_number = models.TextField(blank=True)
    date_joined = models.DateField(auto_now_add=True)
    profile_image_url = models.URLField(blank=True)

    def full_name(self):
        '''Return the member's full name, falling back to their username '''
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.user.username

    def get_absolute_url(self):
        '''Return the detail URL for this member profile '''
        return reverse("project:member_detail", kwargs={"pk": self.pk})

    def __str__(self):
        '''Return a readable string representation of this Member '''
        return f"{self.full_name()} ({self.neighborhood or 'Boston'})"


class Tool(models.Model):
    '''Represents a tool listed by a Member for borrowing or renting '''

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

    owner = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="tools",
    )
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
    daily_rate = models.IntegerField(
        default=0, validators=[MinValueValidator(0)])
    image = models.ImageField(blank=True)
    is_available = models.BooleanField(default=True)

    def is_free(self):
        '''Return True when the tool is offered free to borrow (daily_rate == 0) '''
        return self.daily_rate == 0

    def get_absolute_url(self):
        '''Return the detail URL for this tool '''
        return reverse("project:tool_detail", kwargs={"pk": self.pk})

    def __str__(self):
        '''Return a readable string representation of this Tool '''
        return f"{self.name} (Owner: {self.owner.full_name()}, Available: {self.is_available})"


class Rental(models.Model):
    '''Represents a rental or borrow transaction of a Tool by a Member '''

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        ACTIVE = "active", "Active"
        RETURNED = "returned", "Returned"
        CANCELLED = "cancelled", "Cancelled"

    tool = models.ForeignKey(
        Tool,
        on_delete=models.CASCADE,
        related_name="rentals",
    )
    borrower = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="rentals",
    )
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    total_price = models.FloatField(
        default=0.0, validators=[MinValueValidator(0.0)])

    def __str__(self):
        '''Return a readable string representation of this Rental '''
        return f"{self.tool.name} borrowed by {self.borrower.full_name()} ({self.status})"


class Review(models.Model):
    '''Represents a review left by a Member for a Rental '''

    rental = models.ForeignKey(
        Rental,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    reviewer = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="reviews",
    )
    rating = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    date_posted = models.DateField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["rental", "reviewer"],
                name="unique_review_per_rental_reviewer",
            )
        ]

    def __str__(self):
        '''Return a readable string representation of this Review '''
        return f"Review ({self.rating}/5) by {self.reviewer.full_name()} for {self.rental.tool.name}"
