from django.urls import path
from . import views

app_name = 'reports'

urlpatterns = [
    path('', views.reports_dashboard, name='dashboard'),
    path('daily/', views.generate_daily_report, name='generate_daily'),
    path('summary/', views.generate_summary_report, name='generate_summary'),
    path('timesheet/', views.generate_timesheet, name='generate_timesheet'),
    path('report/<int:pk>/', views.view_report, name='view_report'),
]
