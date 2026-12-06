"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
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
from django.contrib import admin
from django.urls import path
from django.views.generic import TemplateView
from expenses.views import home, doc_sms_chi, dang_ky
from phan_loai_chi_tieu.django_views import goi_y_ai
from django.contrib.auth.views import LoginView, LogoutView
from expenses.doc_hoa_don_ocr import doc_hoa_don
from expenses import wallets, pwa
urlpatterns = [
    path("vi/chon/", wallets.select_wallet, name="select_wallet"),
    path("vi/tao/", wallets.create_wallet, name="create_wallet"),
    path("vi/ma-moi/", wallets.generate_invite, name="generate_invite"),
    path("vi/tham-gia/", wallets.join_wallet, name="join_wallet"),
    path("vi/xoa-thanh-vien/", wallets.remove_member, name="remove_member"),
    path("service-worker.js", pwa.service_worker, name="service_worker"),
    path(
        "",
        TemplateView.as_view(template_name="expenses/trang_chu.html"),
        name="trang_chu",
    ),
    path("vi/", home, name="home"),
    path("dang-ky/", dang_ky, name="dang_ky"),
    path(
        "dang-nhap/",
        LoginView.as_view(template_name="expenses/tai_khoan.html"),
        name="login",
    ),
    path(
        "dang-xuat/",
        LogoutView.as_view(next_page="trang_chu"),
        name="dang_xuat_vi",
    ),
    path("doc-sms-chi/", doc_sms_chi, name="doc_sms_chi"),

    path("goi-y-danh-muc/", goi_y_ai, name="goi_y_danh_muc"),
    path("admin/", admin.site.urls),
    path("doc-hoa-don/", doc_hoa_don, name="doc_hoa_don"),
]