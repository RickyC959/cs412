# File: project/tests.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Unit and integration tests for models, rental workflow, filters, permissions, and reports.

from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Member, Rental, Review, Tool


class ProjectModelTests(TestCase):
    '''Verify pricing, date-overlap, and review-eligibility model rules.'''

    def setUp(self):
        '''Create two sample Boston members and two tools (paid and free).'''
        self.owner_user = User.objects.create_user(username="owner1", password="pw")
        self.borrower_user = User.objects.create_user(username="borrower1", password="pw")
        self.owner = Member.objects.create(
            user=self.owner_user,
            first_name="Alice",
            last_name="Chen",
            neighborhood="Allston",
        )
        self.borrower = Member.objects.create(
            user=self.borrower_user,
            first_name="Ben",
            last_name="Morales",
            neighborhood="Fenway",
        )
        self.paid_tool = Tool.objects.create(
            owner=self.owner,
            name="Cordless Drill",
            category=Tool.Category.POWER_TOOLS,
            condition=Tool.Condition.GOOD,
            daily_rate=15,
            is_available=True,
        )
        self.free_tool = Tool.objects.create(
            owner=self.owner,
            name="Step Ladder",
            category=Tool.Category.OTHER,
            condition=Tool.Condition.GOOD,
            daily_rate=0,
            is_available=True,
        )

    def test_same_day_rental_counts_as_one_day(self):
        '''A same-day rental computes 1 inclusive day and multiplies by daily_rate.'''
        d = date(2026, 12, 10)
        rental = Rental.objects.create(
            tool=self.paid_tool,
            borrower=self.borrower,
            start_date=d,
            end_date=d,
        )
        self.assertEqual(rental.rental_days(), 1)
        self.assertEqual(rental.total_price, 15.0)

    def test_free_tool_rental_total_is_zero(self):
        '''A tool with daily_rate=0 yields total_price=0.0 across multiple days.'''
        rental = Rental.objects.create(
            tool=self.free_tool,
            borrower=self.borrower,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 12),
        )
        self.assertEqual(rental.rental_days(), 3)
        self.assertEqual(rental.total_price, 0.0)

    def test_overlapping_approved_rental_is_rejected(self):
        '''Pending/approved requests overlapping an approved rental fail validation.'''
        Rental.objects.create(
            tool=self.paid_tool,
            borrower=self.borrower,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 12),
            status=Rental.Status.APPROVED,
        )
        overlap = Rental(
            tool=self.paid_tool,
            borrower=self.borrower,
            start_date=date(2026, 12, 12),
            end_date=date(2026, 12, 14),
            status=Rental.Status.PENDING,
        )
        with self.assertRaises(ValidationError):
            overlap.full_clean()

    def test_owner_cannot_rent_own_tool(self):
        '''Tool owner cannot create a rental for their own tool.'''
        self_rental = Rental(
            tool=self.paid_tool,
            borrower=self.owner,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 11),
        )
        with self.assertRaises(ValidationError):
            self_rental.full_clean()

    def test_review_requires_returned_rental_and_borrower(self):
        '''Reviews fail unless rental is returned and reviewer is the borrower.'''
        rental = Rental.objects.create(
            tool=self.paid_tool,
            borrower=self.borrower,
            start_date=date(2026, 12, 10),
            end_date=date(2026, 12, 11),
            status=Rental.Status.ACTIVE,
        )
        premature = Review(rental=rental, reviewer=self.borrower, rating=5)
        with self.assertRaises(ValidationError):
            premature.full_clean()

        rental.status = Rental.Status.RETURNED
        rental.save()

        wrong_reviewer = Review(rental=rental, reviewer=self.owner, rating=5)
        with self.assertRaises(ValidationError):
            wrong_reviewer.full_clean()

        valid_review = Review(rental=rental, reviewer=self.borrower, rating=5, comment="Awesome!")
        valid_review.full_clean()


class ProjectViewAndWorkflowTests(TestCase):
    '''Verify public map/filters, auth permissions, rental lifecycle, and top-tools report.'''

    def setUp(self):
        '''Create two logged-in-capable members and sample tools.'''
        self.u1 = User.objects.create_user(username="u1", password="secret")
        self.u2 = User.objects.create_user(username="u2", password="secret")
        self.m1 = Member.objects.create(
            user=self.u1, first_name="Alice", last_name="One", neighborhood="Allston"
        )
        self.m2 = Member.objects.create(
            user=self.u2, first_name="Bob", last_name="Two", neighborhood="Fenway"
        )
        self.tool_paid = Tool.objects.create(
            owner=self.m1,
            name="Power Drill",
            category=Tool.Category.POWER_TOOLS,
            condition=Tool.Condition.GOOD,
            daily_rate=20,
            is_available=True,
        )
        self.tool_free = Tool.objects.create(
            owner=self.m2,
            name="Garden Trowel",
            category=Tool.Category.GARDENING,
            condition=Tool.Condition.NEW,
            daily_rate=0,
            is_available=False,
        )

    def _assert_no_template_warnings(self, response):
        '''Verify `response` rendered by `self` contains no `string_if_invalid` WARNING markers.'''
        self.assertNotContains(response, "WARNING:")

    def test_public_pages_render_without_warnings(self):
        '''Tool list, tool detail, member detail, and top tools report load cleanly.'''
        for url in (
            reverse("project:tool_list"),
            reverse("project:tool_detail", args=[self.tool_paid.pk]),
            reverse("project:member_detail", args=[self.m1.pk]),
            reverse("project:top_tools_report"),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self._assert_no_template_warnings(resp)

    def test_tool_filters(self):
        '''Filter parameters narrow down displayed tools properly.'''
        resp = self.client.get(reverse("project:tool_list"), {"free_only": "on"})
        self.assertNotContains(resp, "Power Drill")
        self.assertContains(resp, "Garden Trowel")

        resp = self.client.get(
            reverse("project:tool_list"),
            {"neighborhood": "Allston", "available_only": "on", "max_rate": "25"},
        )
        self.assertContains(resp, "Power Drill")
        self.assertNotContains(resp, "Garden Trowel")

    def test_owner_permissions_enforced(self):
        '''Non-owners cannot edit/delete someone else's tool.'''
        self.client.login(username="u2", password="secret")
        resp = self.client.get(reverse("project:tool_update", args=[self.tool_paid.pk]))
        self.assertEqual(resp.status_code, 403)
        resp = self.client.post(reverse("project:tool_delete", args=[self.tool_paid.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_end_to_end_rental_and_review_workflow(self):
        '''Borrower requests -> owner approves/activates/returns -> borrower reviews -> appears in report.'''
        today = date.today()
        self.client.login(username="u2", password="secret")
        resp = self.client.post(
            reverse("project:create_rental", args=[self.tool_paid.pk]),
            {"start_date": today.isoformat(), "end_date": (today + timedelta(days=1)).isoformat()},
        )
        self.assertRedirects(resp, reverse("project:dashboard"))
        rental = Rental.objects.get(tool=self.tool_paid, borrower=self.m2)
        self.assertEqual(rental.status, Rental.Status.PENDING)
        self.assertEqual(rental.total_price, 40.0)

        # Borrower cannot approve own request
        resp = self.client.post(
            reverse("project:update_rental_status", args=[rental.pk, "approve"])
        )
        self.assertEqual(resp.status_code, 403)

        # Owner approves -> activates -> marks returned
        self.client.logout()
        self.client.login(username="u1", password="secret")
        for action in ("approve", "activate", "return"):
            resp = self.client.post(
                reverse("project:update_rental_status", args=[rental.pk, action])
            )
            self.assertRedirects(resp, reverse("project:dashboard"))

        rental.refresh_from_db()
        self.assertEqual(rental.status, Rental.Status.RETURNED)

        # Borrower posts review
        self.client.logout()
        self.client.login(username="u2", password="secret")
        resp = self.client.post(
            reverse("project:create_review", args=[rental.pk]),
            {"rating": 5, "comment": "Smooth pickup in Allston!"},
        )
        self.assertRedirects(resp, reverse("project:tool_detail", args=[self.tool_paid.pk]))

        # Report reflects the review and rental
        report_resp = self.client.get(reverse("project:top_tools_report"))
        self.assertEqual(report_resp.status_code, 200)
        self.assertContains(report_resp, "Power Drill")
        self._assert_no_template_warnings(report_resp)

    def test_authenticated_pages_and_signup_render_without_warnings(self):
        '''Signup, login, dashboard, tool create, member edit, and review form render cleanly.'''
        for url in (reverse("project:signup"), reverse("project:login")):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self._assert_no_template_warnings(resp)

        self.client.login(username="u1", password="secret")
        for url in (
            reverse("project:dashboard"),
            reverse("project:my_profile"),
            reverse("project:tool_create"),
            reverse("project:member_update"),
        ):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200)
            self._assert_no_template_warnings(resp)

    def test_create_profile_flow(self):
        '''CreateMemberView creates User + Member without any map dependencies.'''
        list_resp = self.client.get(reverse("project:tool_list"))
        self.assertNotContains(list_resp, "leaflet")

        resp = self.client.post(
            reverse("project:create_profile"),
            {
                "username": "newneighbor",
                "password1": "StrongPass987!",
                "password2": "StrongPass987!",
                "first_name": "Sam",
                "last_name": "Lee",
                "email": "sam@example.com",
                "neighborhood": "Cambridge",
                "phone_number": "123-456-7890",
                "profile_image_url": "",
            },
        )
        new_member = Member.objects.get(user__username="newneighbor")
        self.assertRedirects(resp, reverse("project:member_detail", args=[new_member.pk]))
        self.assertEqual(new_member.neighborhood, "Cambridge")
