# File: project/tests.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Basic model and ListView/DetailView tests for NeighborTool Hub.

from datetime import date
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Member, Rental, Review, Tool


class ProjectModelTests(TestCase):
    '''Verify core model creation and string helpers.'''

    def setUp(self):
        '''Create sample members and tools for testing.'''
        self.u1 = User.objects.create_user(username="owner1", password="pw")
        self.u2 = User.objects.create_user(username="borrower1", password="pw")
        self.owner = Member.objects.create(
            user=self.u1, first_name="Alice", last_name="Chen", neighborhood="Allston"
        )
        self.borrower = Member.objects.create(
            user=self.u2, first_name="Ben", last_name="Morales", neighborhood="Fenway"
        )
        self.tool = Tool.objects.create(
            owner=self.owner,
            name="Cordless Drill",
            category=Tool.Category.POWER_TOOLS,
            condition=Tool.Condition.GOOD,
            daily_rate=15,
        )

    def test_model_string_representations_and_helpers(self):
        '''Models format __str__ and basic helpers cleanly.'''
        self.assertEqual(self.owner.full_name(), "Alice Chen")
        self.assertFalse(self.tool.is_free())
        rental = Rental.objects.create(
            tool=self.tool,
            borrower=self.borrower,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 10),
            status=Rental.Status.RETURNED,
            total_price=15.0,
        )
        review = Review.objects.create(
            rental=rental, reviewer=self.borrower, rating=5, comment="Great!"
        )
        self.assertIn("Cordless Drill", str(rental))
        self.assertIn("5/5", str(review))


class ProjectBasicViewTests(TestCase):
    '''Verify basic ListView and DetailView pages render cleanly.'''

    def setUp(self):
        '''Create one member and one tool.'''
        u = User.objects.create_user(username="u1", password="pw")
        self.member = Member.objects.create(
            user=u, first_name="Alice", last_name="Chen", neighborhood="Allston"
        )
        self.tool = Tool.objects.create(
            owner=self.member, name="Power Drill", daily_rate=10
        )

    def test_basic_list_and_detail_views(self):
        '''Tool list, tool detail, and member detail return 200 without template warnings.'''
        for url in (
            reverse("project:tool_list"),
            reverse("project:tool_detail", args=[self.tool.pk]),
            reverse("project:member_detail", args=[self.member.pk]),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self.assertNotContains(resp, "WARNING:")
