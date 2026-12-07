# File: project/views.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Basic ListView and DetailView classes to view NeighborTool Hub data.

from django.shortcuts import get_object_or_404
from django.views.generic import DetailView, ListView

from .models import Member, Review, Tool


class ToolListView(ListView):
    '''Display a list of all tools in the database.'''

    model = Tool
    template_name = "project/tool_list.html"
    context_object_name = "tools"

    def get_queryset(self):
        '''Return tools ordered by availability and name.'''
        return Tool.objects.select_related("owner").order_by("-is_available", "name")


class ToolDetailView(DetailView):
    '''Display details and reviews for a single Tool.'''

    model = Tool
    template_name = "project/tool_detail.html"
    context_object_name = "tool"

    def get_object(self):
        '''Fetch the Tool by primary key.'''
        return get_object_or_404(Tool.objects.select_related("owner"), pk=self.kwargs["pk"])

    def get_context_data(self, **kwargs):
        '''Include reviews associated with this tool.'''
        context = super().get_context_data(**kwargs)
        context["reviews"] = Review.objects.filter(
            rental__tool=self.object
        ).select_related("reviewer").order_by("-date_posted")
        return context


class MemberDetailView(DetailView):
    '''Display a Member profile and the tools they own.'''

    model = Member
    template_name = "project/member_detail.html"
    context_object_name = "member"

    def get_context_data(self, **kwargs):
        '''Include the tools owned by this member.'''
        context = super().get_context_data(**kwargs)
        context["tools"] = self.object.tools.order_by("name")
        return context
