# File: project/models.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: all the models that are part of this app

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
        '''Return the full name for this Member (self), or username if blank.'''
        name = f"{self.first_name} {self.last_name}".strip()
        return name or self.user.username

    def average_rating(self):
        '''Return the average rating across reviews on tools owned by self.'''
        result = Review.objects.filter(
            rental__tool__owner=self
        ).aggregate(avg=Avg("rating"))
        return result["avg"]

    def get_absolute_url(self):
        '''Return the detail URL for this member (self).'''
        return reverse("project:member_detail", kwargs={"pk": self.pk})

    def __str__(self):
        '''Return a string representation of this Member (self).'''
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
        '''Return True if this tool (self) is free to borrow.'''
        return self.daily_rate == 0

    def average_rating(self):
        '''Return the average review rating for this tool (self), or None if no reviews.'''
        result = Review.objects.filter(
            rental__tool=self
        ).aggregate(avg=Avg("rating"))
        return result["avg"]

    def review_count(self):
        '''Return how many reviews this tool (self) has.'''
        return Review.objects.filter(rental__tool=self).count()

    def has_date_conflict(self, start_date, end_date, exclude_rental_pk=None):
        '''Check if self has an approved/active rental overlapping start_date to end_date (skips exclude_rental_pk).'''
        # overlap if existing start <= new end and existing end >= new start
        conflicts = self.rentals.filter(
            status__in=[Rental.Status.APPROVED, Rental.Status.ACTIVE],
            start_date__lte=end_date,
            end_date__gte=start_date,
        )
        if exclude_rental_pk is not None:
            conflicts = conflicts.exclude(pk=exclude_rental_pk)
        return conflicts.exists()

    def get_absolute_url(self):
        '''Return the detail URL for this tool (self).'''
        return reverse("project:tool_detail", kwargs={"pk": self.pk})

    def __str__(self):
        '''Return a string representation of this Tool (self).'''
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
        '''Return number of days for this rental (self), counting same-day as 1 day.'''
        if self.start_date and self.end_date and self.end_date >= self.start_date:
            # +1 so picking the same start and end date still counts as 1 day
            return (self.end_date - self.start_date).days + 1
        return 0

    def calculate_total_price(self):
        '''Calculate total price for this rental (self) from rental days * daily_rate.'''
        if self.tool_id and self.start_date and self.end_date:
            return float(self.rental_days() * self.tool.daily_rate)
        return 0.0

    def clean(self):
        '''Check dates, self-borrowing, tool availability, and overlaps for self.'''
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("End date cannot be earlier than start date.")
        if self.tool_id and self.borrower_id and self.tool.owner_id == self.borrower_id:
            raise ValidationError("You cannot borrow or rent your own tool.")
        # only check is_available for pending/approved so active rentals can still be marked returned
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
        '''Recalculate total_price on self before saving with *args and **kwargs.'''
        # always recompute total_price on the server before saving
        if self.tool_id and self.start_date and self.end_date:
            self.total_price = self.calculate_total_price()
        super().save(*args, **kwargs)

    def __str__(self):
        '''Return a string representation of this Rental (self).'''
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
        '''Make sure self is only posted by the borrower after the rental is returned.'''
        super().clean()
        if self.rental_id:
            if self.rental.status != Rental.Status.RETURNED:
                raise ValidationError("Reviews can only be posted for returned rentals.")
            if self.reviewer_id and self.reviewer_id != self.rental.borrower_id:
                raise ValidationError("Only the borrower for this rental can post a review.")

    def __str__(self):
        '''Return a string representation of this Review (self).'''
        return f"Review ({self.rating}/5) by {self.reviewer.full_name()} for {self.rental.tool.name}"
