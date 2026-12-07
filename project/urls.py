# File: project/urls.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: URL routing for NeighborTool Hub views and authentication.

from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

app_name = "project"

urlpatterns = [
    path("", views.ToolListView.as_view(), name="tool_list"),
    path("tools/new/", views.ToolCreateView.as_view(), name="tool_create"),
    path("tools/<int:pk>/", views.ToolDetailView.as_view(), name="tool_detail"),
    path("tools/<int:pk>/edit/", views.ToolUpdateView.as_view(), name="tool_update"),
    path("tools/<int:pk>/delete/", views.ToolDeleteView.as_view(), name="tool_delete"),
    path("profile/", views.MemberDetailView.as_view(), name="my_profile"),
    path("profile/edit/", views.UpdateMemberView.as_view(), name="member_update"),
    path("members/<int:pk>/", views.MemberDetailView.as_view(), name="member_detail"),
    path("signup/", views.CreateMemberView.as_view(), name="signup"),
    path("create_profile/", views.CreateMemberView.as_view(), name="create_profile"),
    path("login/", auth_views.LoginView.as_view(template_name="project/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(template_name="project/logged_out.html"), name="logout"),
]
