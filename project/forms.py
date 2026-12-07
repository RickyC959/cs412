# File: project/forms.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Forms for member profiles, tool listings, rental requests, and reviews.

from django import forms
from .models import Member, Rental, Review, Tool


class CreateMemberForm(forms.ModelForm):
    '''Form for creating a Member profile during registration.'''

    class Meta:
        model = Member
        fields = [
            "first_name",
            "last_name",
            "email",
            "neighborhood",
            "phone_number",
            "profile_image_url",
        ]
        widgets = {
            "first_name": forms.TextInput(),
            "last_name": forms.TextInput(),
            "email": forms.EmailInput(),
            "neighborhood": forms.TextInput(),
            "phone_number": forms.TextInput(),
            "profile_image_url": forms.URLInput(),
        }


class UpdateMemberForm(CreateMemberForm):
    '''Form for updating an existing Member profile.'''


class CreateToolForm(forms.ModelForm):
    '''Form for creating a new Tool listing.'''

    class Meta:
        model = Tool
        fields = [
            "name",
            "description",
            "category",
            "condition",
            "daily_rate",
            "image",
            "is_available",
        ]
        labels = {
            "daily_rate": "Daily Rate (0 = free to borrow)",
        }
        widgets = {
            "name": forms.TextInput(),
            "description": forms.Textarea(attrs={"rows": 4}),
            "daily_rate": forms.NumberInput(attrs={"min": 0}),
        }


class UpdateToolForm(CreateToolForm):
    '''Form for updating an existing Tool listing.'''


class CreateRentalForm(forms.ModelForm):
    '''Form for requesting a Tool rental for a date range.'''

    class Meta:
        model = Rental
        fields = ["start_date", "end_date"]
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }


class CreateReviewForm(forms.ModelForm):
    '''Form for posting a rating (1-5) and comment on a returned Rental.'''

    class Meta:
        model = Review
        fields = ["rating", "comment"]
        widgets = {
            "rating": forms.Select(choices=[(5, "5"), (4, "4"), (3, "3"), (2, "2"), (1, "1")]),
            "comment": forms.Textarea(attrs={"rows": 3}),
        }
