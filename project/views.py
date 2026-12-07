# File: project/views.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Views for NeighborTool Hub list/detail pages, user authentication, and tool/member CRUD.

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from .forms import (
    CreateMemberForm,
    CreateRentalForm,
    CreateReviewForm,
    CreateToolForm,
    UpdateMemberForm,
    UpdateToolForm,
)
from .models import Member, Rental, Review, Tool


class ToolListView(ListView):
    '''Public browse and search list of tools with attribute and neighborhood filters.'''

    model = Tool
    template_name = "project/tool_list.html"
    context_object_name = "tools"

    def get_queryset(self):
        '''Filter Tool records for `self` using optional GET query parameters.'''
        # Use distinct=True on review_total so multiple rentals do not inflate review counts.
        qs = Tool.objects.select_related("owner").annotate(
            avg_rating=Avg("rentals__reviews__rating"),
            review_total=Count("rentals__reviews", distinct=True),
        ).order_by("-is_available", "name")

        q = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        condition = self.request.GET.get("condition", "").strip()
        max_rate = self.request.GET.get("max_rate", "").strip()
        neighborhood = self.request.GET.get("neighborhood", "").strip()

        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(description__icontains=q)
                | Q(owner__neighborhood__icontains=q)
                | Q(owner__first_name__icontains=q)
                | Q(owner__last_name__icontains=q)
            )
        if category:
            qs = qs.filter(category=category)
        if condition:
            qs = qs.filter(condition=condition)
        if max_rate.isdigit():
            qs = qs.filter(daily_rate__lte=int(max_rate))
        if self.request.GET.get("free_only"):
            qs = qs.filter(daily_rate=0)
        if neighborhood:
            qs = qs.filter(owner__neighborhood__iexact=neighborhood)
        if self.request.GET.get("available_only"):
            qs = qs.filter(is_available=True)
        return qs

    def get_context_data(self, **kwargs):
        '''Add filter dropdown options and retained GET filter values to `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        context["categories"] = Tool.Category.choices
        context["conditions"] = Tool.Condition.choices
        context["neighborhoods"] = list(
            Member.objects.exclude(neighborhood="")
            .values_list("neighborhood", flat=True)
            .distinct()
            .order_by("neighborhood")
        )
        context["filters"] = {
            "q": self.request.GET.get("q", ""),
            "category": self.request.GET.get("category", ""),
            "condition": self.request.GET.get("condition", ""),
            "max_rate": self.request.GET.get("max_rate", ""),
            "free_only": bool(self.request.GET.get("free_only")),
            "neighborhood": self.request.GET.get("neighborhood", ""),
            "available_only": bool(self.request.GET.get("available_only")),
        }
        return context


class ToolDetailView(DetailView):
    '''Display details and reviews for a single Tool.'''

    model = Tool
    template_name = "project/tool_detail.html"
    context_object_name = "tool"

    def get_object(self):
        '''Fetch the Tool matching `self.kwargs["pk"]`.'''
        return get_object_or_404(Tool.objects.select_related("owner"), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        '''Add booked dates, reviews, average rating, ownership flag, and rental form to `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        tool = self.object
        member = (
            Member.objects.filter(user=self.request.user).first()
            if self.request.user.is_authenticated
            else None
        )
        is_owner = member is not None and tool.owner_id == member.pk

        context["booked_rentals"] = tool.rentals.filter(
            status__in=[Rental.Status.APPROVED, Rental.Status.ACTIVE]
        ).order_by("start_date")
        context["reviews"] = Review.objects.filter(
            rental__tool=tool
        ).select_related("reviewer").order_by("-date_posted", "-pk")
        context["avg_rating"] = tool.average_rating()
        context["is_owner"] = is_owner
        context["rental_form"] = CreateRentalForm() if (member and not is_owner) else None
        return context


class ToolCreateView(LoginRequiredMixin, CreateView):
    '''Allow an authenticated Member to create a new Tool listing.'''

    model = Tool
    form_class = CreateToolForm
    template_name = "project/tool_form.html"

    def get_login_url(self):
        '''Return the login URL for `self` when an unauthenticated user visits.'''
        return reverse("project:login")

    def get_success_url(self):
        '''Redirect to the newly created Tool detail page (`self.object`).'''
        return reverse("project:tool_detail", kwargs={"pk": self.object.pk})

    def form_valid(self, form):
        '''Assign the logged-in Member as `form.instance.owner` before saving `form`.'''
        form.instance.owner = Member.objects.get(user=self.request.user)
        messages.success(self.request, f'Tool "{form.instance.name}" listed!')
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        '''Include heading and button labels alongside `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        context["page_title"] = "List a New Tool"
        context["submit_label"] = "Publish Tool"
        return context


class ToolUpdateView(LoginRequiredMixin, UpdateView):
    '''Allow a Tool owner to edit their Tool listing.'''

    model = Tool
    form_class = UpdateToolForm
    template_name = "project/tool_form.html"

    def get_login_url(self):
        '''Return the login URL for `self`.'''
        return reverse("project:login")

    def dispatch(self, request, *args, **kwargs):
        '''Verify `request.user` owns the target Tool before dispatching `*args`, `**kwargs`.'''
        if request.user.is_authenticated:
            tool = self.get_object()
            if tool.owner.user != request.user:
                return HttpResponseForbidden("Only the tool owner can edit this listing.")
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        '''Redirect back to the updated Tool detail page (`self.object`).'''
        return reverse("project:tool_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        '''Include edit heading and submit button labels alongside `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        context["page_title"] = f"Edit {self.object.name}"
        context["submit_label"] = "Save Changes"
        return context


class ToolDeleteView(LoginRequiredMixin, DeleteView):
    '''Allow a Tool owner to delete their Tool listing.'''

    model = Tool
    template_name = "project/tool_confirm_delete.html"

    def get_login_url(self):
        '''Return the login URL for `self`.'''
        return reverse("project:login")

    def dispatch(self, request, *args, **kwargs):
        '''Verify `request.user` owns the target Tool before dispatching `*args`, `**kwargs`.'''
        if request.user.is_authenticated:
            tool = self.get_object()
            if tool.owner.user != request.user:
                return HttpResponseForbidden("Only the tool owner can delete this listing.")
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        '''Redirect to the Member dashboard after deleting `self.object`.'''
        return reverse("project:dashboard")


class MemberDetailView(DetailView):
    '''Display a Member profile (by pk, or the logged-in user at /profile/).'''

    model = Member
    template_name = "project/member_detail.html"
    context_object_name = "member"

    def dispatch(self, request, *args, **kwargs):
        '''Redirect anonymous `request` visitors accessing /profile/ without a pk to login.'''
        if "pk" not in kwargs and not request.user.is_authenticated:
            return redirect(f"{reverse('project:login')}?next={request.path}")
        return super().dispatch(request, *args, **kwargs)

    def get_object(self):
        '''Return the Member matching `self.kwargs["pk"]`, or the logged-in user's Member.'''
        if "pk" in self.kwargs:
            return get_object_or_404(Member, pk=self.kwargs["pk"])
        return get_object_or_404(Member, user=self.request.user)

    def get_context_data(self, **kwargs):
        '''Add owned tools, received reviews, and `is_self` flag to `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        member = self.object
        context["tools"] = member.tools.order_by("-is_available", "name")
        context["reviews_received"] = Review.objects.filter(
            rental__tool__owner=member
        ).select_related("reviewer", "rental__tool").order_by("-date_posted", "-pk")
        context["is_self"] = self.request.user.is_authenticated and member.user == self.request.user
        return context


class UpdateMemberView(LoginRequiredMixin, UpdateView):
    '''Allow the logged-in Member to update their own profile.'''

    model = Member
    form_class = UpdateMemberForm
    template_name = "project/member_form.html"

    def get_login_url(self):
        '''Return the login URL for `self`.'''
        return reverse("project:login")

    def get_object(self):
        '''Return the Member associated with `self.request.user`.'''
        return Member.objects.get(user=self.request.user)

    def get_success_url(self):
        '''Redirect to the updated Member profile page (`self.object`).'''
        return reverse("project:member_detail", kwargs={"pk": self.object.pk})


class CreateMemberView(CreateView):
    '''Register a new Django User and linked Member profile together.'''

    template_name = "project/signup.html"
    model = Member
    form_class = CreateMemberForm

    def get_success_url(self):
        '''Redirect to the new Member profile page (`self.object`).'''
        return reverse("project:member_detail", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        '''Include `UserCreationForm` alongside the Member `form` in `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        if "user_form" not in context:
            context["user_form"] = UserCreationForm()
        return context

    def form_valid(self, form):
        '''Validate `UserCreationForm`, create User + Member atomically, log in, and save `form`.'''
        user_form = UserCreationForm(self.request.POST)
        if user_form.is_valid():
            # Wrap User + Member creation in an atomic block so partial accounts cannot persist.
            with transaction.atomic():
                user = user_form.save()
                login(
                    self.request,
                    user,
                    backend="django.contrib.auth.backends.ModelBackend",
                )
                form.instance.user = user
                return super().form_valid(form)
        context = self.get_context_data(form=form)
        context["user_form"] = user_form
        return self.render_to_response(context)


class DashboardView(LoginRequiredMixin, TemplateView):
    '''Show a Member's listed tools, incoming rental requests, and outgoing borrowings.'''

    template_name = "project/dashboard.html"

    def get_login_url(self):
        '''Return the login URL for `self`.'''
        return reverse("project:login")

    def get_context_data(self, **kwargs):
        '''Gather owned tools, incoming/outgoing rentals, review status, and totals into `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        member = Member.objects.get(user=self.request.user)
        incoming = Rental.objects.filter(tool__owner=member).select_related(
            "tool", "borrower"
        ).order_by("-pk")
        outgoing = Rental.objects.filter(borrower=member).select_related(
            "tool", "tool__owner"
        ).order_by("-pk")
        # Include approved/active/returned (exclude pending/cancelled) when computing committed totals.
        confirmed = [Rental.Status.APPROVED, Rental.Status.ACTIVE, Rental.Status.RETURNED]

        context["member"] = member
        context["my_tools"] = member.tools.order_by("-is_available", "name")
        context["incoming_rentals"] = incoming
        context["my_rentals"] = outgoing
        context["reviewed_rental_ids"] = set(
            Review.objects.filter(reviewer=member).values_list("rental_id", flat=True)
        )
        context["pending_incoming_count"] = incoming.filter(
            status=Rental.Status.PENDING
        ).count()
        context["total_earnings"] = (
            incoming.filter(status__in=confirmed).aggregate(total=Sum("total_price"))["total"]
            or 0.0
        )
        context["total_spent"] = (
            outgoing.filter(status__in=confirmed).aggregate(total=Sum("total_price"))["total"]
            or 0.0
        )
        return context


@login_required(login_url=reverse_lazy("project:login"))
@require_POST
def create_rental(request, tool_pk):
    '''Handle POST `request` to submit a pending Rental for Tool `tool_pk` after validation.'''
    member = Member.objects.get(user=request.user)
    tool = get_object_or_404(Tool.objects.select_related("owner"), pk=tool_pk)
    # Pre-bind tool and borrower on the unsaved instance so Rental.clean() runs during form.is_valid().
    form = CreateRentalForm(request.POST, instance=Rental(tool=tool, borrower=member))

    if form.is_valid():
        rental = form.save()
        messages.success(
            request,
            f'Rental request submitted for "{tool.name}" ({rental.rental_days()} day(s), ${rental.total_price:.2f}).',
        )
        return redirect("project:dashboard")

    return render(
        request,
        "project/tool_detail.html",
        {
            "tool": tool,
            "booked_rentals": tool.rentals.filter(
                status__in=[Rental.Status.APPROVED, Rental.Status.ACTIVE]
            ).order_by("start_date"),
            "reviews": Review.objects.filter(rental__tool=tool)
            .select_related("reviewer")
            .order_by("-date_posted", "-pk"),
            "avg_rating": tool.average_rating(),
            "is_owner": tool.owner_id == member.pk,
            "rental_form": form,
        },
    )


@login_required(login_url=reverse_lazy("project:login"))
@require_POST
def update_rental_status(request, pk, action):
    '''Transition Rental `pk` according to `action` when requested by an authorized `request.user`.'''
    member = Member.objects.get(user=request.user)
    rental = get_object_or_404(
        Rental.objects.select_related("tool", "tool__owner", "borrower"), pk=pk
    )

    # Enforce role-based permissions: only owners manage fulfillment; only borrowers cancel.
    if action in ("approve", "decline", "activate", "return") and rental.tool.owner != member:
        return HttpResponseForbidden("Only the tool owner can perform this action.")
    if action == "cancel" and rental.borrower != member:
        return HttpResponseForbidden("Only the borrower can cancel this request.")

    # Allowed (source_statuses, target_status) state transitions.
    transitions = {
        "approve": ((Rental.Status.PENDING,), Rental.Status.APPROVED),
        "decline": ((Rental.Status.PENDING,), Rental.Status.CANCELLED),
        "activate": ((Rental.Status.APPROVED,), Rental.Status.ACTIVE),
        "return": ((Rental.Status.APPROVED, Rental.Status.ACTIVE), Rental.Status.RETURNED),
        "cancel": ((Rental.Status.PENDING, Rental.Status.APPROVED), Rental.Status.CANCELLED),
    }
    if action not in transitions:
        messages.error(request, "Unknown rental action.")
        return redirect("project:dashboard")

    allowed_from, next_status = transitions[action]
    if rental.status not in allowed_from:
        messages.error(request, f"Cannot {action} a rental with status {rental.status}.")
        return redirect("project:dashboard")

    # Re-check conflicts at approval time in case another pending request was approved first.
    if action == "approve" and (
        not rental.tool.is_available
        or rental.tool.has_date_conflict(rental.start_date, rental.end_date, exclude_rental_pk=rental.pk)
    ):
        messages.error(request, "Cannot approve: tool is unavailable or dates conflict.")
        return redirect("project:dashboard")

    rental.status = next_status
    rental.save()
    messages.success(
        request, f'Rental for "{rental.tool.name}" updated to {rental.get_status_display()}.'
    )
    return redirect("project:dashboard")


@login_required(login_url=reverse_lazy("project:login"))
def create_review(request, rental_pk):
    '''Allow the borrower on returned Rental `rental_pk` to view or submit a Review via `request`.'''
    member = Member.objects.get(user=request.user)
    rental = get_object_or_404(
        Rental.objects.select_related("tool", "tool__owner", "borrower"), pk=rental_pk
    )

    if rental.borrower != member:
        return HttpResponseForbidden("Only the borrower on this rental can post a review.")
    if rental.status != Rental.Status.RETURNED:
        messages.error(request, "You can only review a rental after it has been returned.")
        return redirect("project:dashboard")
    if Review.objects.filter(rental=rental, reviewer=member).exists():
        messages.info(request, "You have already reviewed this rental.")
        return redirect("project:tool_detail", pk=rental.tool_id)

    if request.method == "POST":
        # Pre-bind rental and reviewer on instance so Review.clean() runs during form.is_valid().
        form = CreateReviewForm(request.POST, instance=Review(rental=rental, reviewer=member))
        if form.is_valid():
            form.save()
            messages.success(request, "Thank you for reviewing this tool!")
            return redirect("project:tool_detail", pk=rental.tool_id)
    else:
        form = CreateReviewForm()

    return render(request, "project/review_form.html", {"form": form, "rental": rental})


class TopToolsReportView(TemplateView):
    '''Analytics report showing top-rated and most-rented tools via Django ORM aggregations.'''

    template_name = "project/top_tools_report.html"

    def get_context_data(self, **kwargs):
        '''Compute summary metrics, top-rated tools, and most-rented tools into `**kwargs`.'''
        context = super().get_context_data(**kwargs)
        category = self.request.GET.get("category", "").strip()
        neighborhood = self.request.GET.get("neighborhood", "").strip()

        base_qs = Tool.objects.select_related("owner")
        if category:
            base_qs = base_qs.filter(category=category)
        if neighborhood:
            base_qs = base_qs.filter(owner__neighborhood__iexact=neighborhood)

        confirmed = [Rental.Status.APPROVED, Rental.Status.ACTIVE, Rental.Status.RETURNED]
        # Use distinct=True on Count aggregations so joining rentals and reviews does not double-count.
        annotated = base_qs.annotate(
            avg_rating=Avg("rentals__reviews__rating"),
            review_count=Count("rentals__reviews", distinct=True),
            rental_count=Count(
                "rentals",
                filter=~Q(rentals__status=Rental.Status.CANCELLED),
                distinct=True,
            ),
            completed_count=Count(
                "rentals",
                filter=Q(rentals__status=Rental.Status.RETURNED),
                distinct=True,
            ),
            revenue=Sum(
                "rentals__total_price",
                filter=Q(rentals__status__in=confirmed),
            ),
        )

        summary_tools = base_qs.aggregate(
            total_tools=Count("id", distinct=True),
            free_tools=Count("id", filter=Q(daily_rate=0), distinct=True),
            avg_daily_rate=Avg("daily_rate"),
        )
        summary_rentals = Rental.objects.filter(
            tool__in=base_qs, status__in=confirmed
        ).aggregate(
            total_rentals=Count("id"),
            total_value=Sum("total_price"),
        )

        context.update(
            {
                "top_rated_tools": annotated.filter(review_count__gt=0).order_by(
                    "-avg_rating", "-review_count", "name"
                )[:10],
                "most_rented_tools": annotated.filter(rental_count__gt=0).order_by(
                    "-rental_count", "-revenue", "name"
                )[:10],
                "summary": {
                    "total_tools": summary_tools["total_tools"] or 0,
                    "free_tools": summary_tools["free_tools"] or 0,
                    "avg_daily_rate": summary_tools["avg_daily_rate"] or 0.0,
                    "total_rentals": summary_rentals["total_rentals"] or 0,
                    "total_value": summary_rentals["total_value"] or 0.0,
                },
                "categories": Tool.Category.choices,
                "neighborhoods": list(
                    Member.objects.exclude(neighborhood="")
                    .values_list("neighborhood", flat=True)
                    .distinct()
                    .order_by("neighborhood")
                ),
                "selected_category": category,
                "selected_neighborhood": neighborhood,
            }
        )
        return context
