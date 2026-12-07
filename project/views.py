# File: project/views.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Views for NeighborTool Hub list/detail pages, user authentication, and tool/member CRUD.

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CreateMemberForm, CreateToolForm, UpdateMemberForm, UpdateToolForm
from .models import Member, Review, Tool


class ToolListView(ListView):
    '''Display a list of all tools in the database.'''

    model = Tool
    template_name = "project/tool_list.html"
    context_object_name = "tools"

    def get_queryset(self):
        '''Return all Tool records for `self` ordered by availability and name.'''
        return Tool.objects.select_related("owner").order_by("-is_available", "name")


class ToolDetailView(DetailView):
    '''Display details and reviews for a single Tool.'''

    model = Tool
    template_name = "project/tool_detail.html"
    context_object_name = "tool"

    def get_object(self):
        '''Fetch the Tool matching `self.kwargs["pk"]`.'''
        return get_object_or_404(Tool.objects.select_related("owner"), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        '''Add reviews and ownership check to context (`**kwargs`) for `self.object`.'''
        context = super().get_context_data(**kwargs)
        context["reviews"] = Review.objects.filter(
            rental__tool=self.object
        ).select_related("reviewer").order_by("-date_posted", "-pk")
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
        '''Redirect to the tool list after deleting `self.object`.'''
        return reverse("project:tool_list")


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
