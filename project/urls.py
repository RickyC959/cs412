# File: project/urls.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: URL routing for basic NeighborTool Hub list and detail views.

from django.urls import path
from . import views

app_name = "project"

urlpatterns = [
    path("", views.ToolListView.as_view(), name="tool_list"),
    path("tools/<int:pk>/", views.ToolDetailView.as_view(), name="tool_detail"),
    path("members/<int:pk>/", views.MemberDetailView.as_view(), name="member_detail"),
]
