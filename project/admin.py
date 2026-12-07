# File: project/admin.py
# Author: Ricky Cui (rcui1@bu.edu), 12/3/2026
# Description: Admin site registrations for project models.

from django.contrib import admin
from .models import Member, Rental, Review, Tool

admin.site.register(Member)
admin.site.register(Tool)
admin.site.register(Rental)
admin.site.register(Review)
