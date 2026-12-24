"""orderflow URL Configuration

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/3.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
# from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView
from orderapi import booking_views, views
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('staff/', TemplateView.as_view(template_name='staff/orders.html'), name='staff-portal'),
    path('api/products/', views.ProductList.as_view(), name='product-list'),
    path('api/products/<int:pk>/', views.ProductDetail.as_view(), name='product-detail'),
    # path('api/users/', views.UserList.as_view(), name='user-list'),
    # path('api/users/<int:pk>/', views.UserDetail.as_view(), name='user-detail'),
    path('api/orders/', views.LatestOrder.as_view(), name='order-get-latest'),
    path('api/orders/placed/', booking_views.PlacedOrderList.as_view(), name='order-placed-list'),
    path('api/orders/<int:pk>/book/', booking_views.BookOrder.as_view(), name='order-book'),
    path('api/slots/', booking_views.SlotList.as_view(), name='slot-list'),
    path('api/staff/orders/', booking_views.StaffOrderList.as_view(), name='staff-order-list'),
    path('api/staff/orders/<int:pk>/confirm/', booking_views.ConfirmBooking.as_view(), name='staff-order-confirm'),
    path('api/staff/orders/<int:pk>/deliver/', booking_views.ConfirmDelivery.as_view(), name='staff-order-deliver'),
    path('api/staff/slots/', booking_views.StaffSlotCreate.as_view(), name='staff-slot-create'),
    # path('api/orders/<int:pk>/', views.OrderDetail.as_view(), name='order-detail'),
    path('api/cart/items/', views.CartItemCreateList.as_view(), name='cart-item-create-list'),
    path('api/cart/items/<int:pk>/', views.CartItemDetail.as_view(), name='cart-item-detail'),
    path('api/register/', views.UserRegistrationView.as_view(), name='user-registration'),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh')
]
