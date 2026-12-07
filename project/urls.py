# File: project/urls.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: URL routing for NeighborTool Hub views, rental actions, reviews, and authentication.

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
    path("tools/<int:tool_pk>/rent/", views.create_rental, name="create_rental"),
    # Keep specific /review/ route above generic /<str:action>/ so "review" is not matched as an action.
    path("rentals/<int:rental_pk>/review/", views.create_review, name="create_review"),
    path("rentals/<int:pk>/<str:action>/", views.update_rental_status, name="update_rental_status"),
    path("profile/", views.MemberDetailView.as_view(), name="my_profile"),
    path("profile/edit/", views.UpdateMemberView.as_view(), name="member_update"),
    path("members/<int:pk>/", views.MemberDetailView.as_view(), name="member_detail"),
    path("dashboard/", views.DashboardView.as_view(), name="dashboard"),
    path("reports/top-tools/", views.TopToolsReportView.as_view(), name="top_tools_report"),
    path("signup/", views.CreateMemberView.as_view(), name="signup"),
    path("create_profile/", views.CreateMemberView.as_view(), name="create_profile"),
    path("login/", auth_views.LoginView.as_view(template_name="project/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(template_name="project/logged_out.html"), name="logout"),
]
