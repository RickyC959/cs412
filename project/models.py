# File: project/models.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Data models for the neighborhood tool-sharing application (Member, Tool, Rental, Review).

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg
from django.urls import reverse


class Member(models.Model):
    '''Represents a community member who can list tools as an owner and borrow tools.'''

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
        '''Return the full name for this Member (`self`), falling back to username.'''
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.user.username

    def average_rating(self):
        '''Return the average rating across reviews on tools owned by this Member (`self`).'''
        result = Review.objects.filter(
            rental__tool__owner=self
        ).aggregate(avg=Avg("rating"))
        return result["avg"]

    def get_absolute_url(self):
        '''Return the detail URL for this Member (`self`).'''
        return reverse("project:member_detail", kwargs={"pk": self.pk})

    def __str__(self):
        '''Return a readable string representation of this Member (`self`).'''
        return f"{self.full_name()} ({self.neighborhood or 'Boston'})"


class Tool(models.Model):
    '''Represents a tool listed by a Member for borrowing or renting.'''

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
        default=0, validators=[MinValueValidator(0)]
    )
    image = models.ImageField(blank=True)
    is_available = models.BooleanField(default=True)

    def is_free(self):
        '''Return True when this Tool (`self`) is offered free to borrow (daily_rate == 0).'''
        return self.daily_rate == 0

    def average_rating(self):
        '''Return the average review rating for this Tool (`self`), or None if unrated.'''
        result = Review.objects.filter(
            rental__tool=self
        ).aggregate(avg=Avg("rating"))
        return result["avg"]

    def review_count(self):
        '''Return the total number of reviews associated with this Tool (`self`).'''
        return Review.objects.filter(rental__tool=self).count()

    def has_date_conflict(self, start_date, end_date, exclude_rental_pk=None):
        '''Check whether any approved/active rental on `self` overlaps [`start_date`, `end_date`]; ignores `exclude_rental_pk` when updating an existing rental.'''
        # Two closed date intervals [a, b] and [c, d] overlap iff a <= d and b >= c.
        conflicts = self.rentals.filter(
            status__in=[Rental.Status.APPROVED, Rental.Status.ACTIVE],
            start_date__lte=end_date,
            end_date__gte=start_date,
        )
        if exclude_rental_pk is not None:
            conflicts = conflicts.exclude(pk=exclude_rental_pk)
        return conflicts.exists()

    def get_absolute_url(self):
        '''Return the detail URL for this Tool (`self`).'''
        return reverse("project:tool_detail", kwargs={"pk": self.pk})

    def __str__(self):
        '''Return a readable string representation of this Tool (`self`).'''
        return f"{self.name} (Owner: {self.owner.full_name()}, Available: {self.is_available})"


class Rental(models.Model):
    '''Represents a rental or borrow transaction of a Tool by a Member.'''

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
        default=0.0, validators=[MinValueValidator(0.0)]
    )

    def rental_days(self):
        '''Return inclusive number of days for this Rental (`self`); same-day counts as 1 day.'''
        if self.start_date and self.end_date and self.end_date >= self.start_date:
            # Add 1 so start_date == end_date bills for 1 full day rather than 0.
            return (self.end_date - self.start_date).days + 1
        return 0

    def calculate_total_price(self):
        '''Compute total rental price for this Rental (`self`) from inclusive days and tool daily_rate.'''
        if self.tool_id and self.start_date and self.end_date:
            return float(self.rental_days() * self.tool.daily_rate)
        return 0.0

    def clean(self):
        '''Validate date order, self-borrowing, availability, and date-range overlaps for `self`.'''
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("End date cannot be earlier than start date.")
        if self.tool_id and self.borrower_id and self.tool.owner_id == self.borrower_id:
            raise ValidationError("You cannot borrow or rent your own tool.")
        # Only block pending/approved states when unavailable so active rentals can still be returned.
        if self.tool_id and self.status in (self.Status.PENDING, self.Status.APPROVED):
            if not self.tool.is_available:
                raise ValidationError("This tool is currently marked as unavailable.")
        if (
            self.tool_id
            and self.start_date
            and self.end_date
            and self.status in (self.Status.PENDING, self.Status.APPROVED, self.Status.ACTIVE)
        ):
            if self.tool.has_date_conflict(self.start_date, self.end_date, exclude_rental_pk=self.pk):
                raise ValidationError("Those dates overlap an existing approved or active rental.")

    def save(self, *args, **kwargs):
        '''Auto-compute total_price for `self` before forwarding `*args` and `**kwargs` to `Model.save()`.'''
        # Keep server-computed total_price authoritative whenever dates and tool are present.
        if self.tool_id and self.start_date and self.end_date:
            self.total_price = self.calculate_total_price()
        super().save(*args, **kwargs)

    def __str__(self):
        '''Return a readable string representation of this Rental (`self`).'''
        return f"{self.tool.name} borrowed by {self.borrower.full_name()} ({self.status})"


class Review(models.Model):
    '''Represents a review left by a borrowing Member after a Rental is returned.'''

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

    def clean(self):
        '''Validate that `self` is only posted by the borrower after the rental is returned.'''
        super().clean()
        if self.rental_id:
            if self.rental.status != Rental.Status.RETURNED:
                raise ValidationError("Reviews can only be posted for returned rentals.")
            if self.reviewer_id and self.reviewer_id != self.rental.borrower_id:
                raise ValidationError("Only the borrower for this rental can post a review.")

    def __str__(self):
        '''Return a readable string representation of this Review (`self`).'''
        return f"Review ({self.rating}/5) by {self.reviewer.full_name()} for {self.rental.tool.name}"
