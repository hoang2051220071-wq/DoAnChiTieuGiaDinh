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
from expenses.admin import so_nha_admin
from django.urls import path, include
from django.views.generic import TemplateView
from expenses.views import home, doc_sms_chi, dang_ky
from phan_loai_chi_tieu.django_views import goi_y_ai
from django.contrib.auth.views import LoginView, LogoutView
from expenses.doc_hoa_don_ocr import doc_hoa_don
from expenses import wallets, pwa, v4_views as v4
from django.contrib.auth import views as auth_views
from expenses import imports as bulk_import
from expenses.health import health
urlpatterns = [
    path("healthz/",health,name="healthz"),
    path("vi/nhap-mau.csv",bulk_import.template_download,name="import_template"),
    path("vi/<int:pk>/nhap-giao-dich/",bulk_import.import_page,name="import_upload"),
    path("vi/<int:pk>/nhap-giao-dich/<int:item>/",bulk_import.import_preview,name="import_preview"),
    path("vi/<int:pk>/nhap-giao-dich/<int:item>/xac-nhan/",bulk_import.import_confirm,name="import_confirm"),
    path("api/",include("expenses.api_urls")),
    path("quen-mat-khau/",v4.ResetView.as_view(),name="password_reset"),
    path("quen-mat-khau/da-gui/",auth_views.PasswordResetDoneView.as_view(template_name="expenses/reset_done.html"),name="password_reset_done"),
    path("dat-lai-mat-khau/<uidb64>/<token>/",auth_views.PasswordResetConfirmView.as_view(template_name="expenses/reset_confirm.html"),name="password_reset_confirm"),
    path("dat-lai-mat-khau/xong/",auth_views.PasswordResetCompleteView.as_view(template_name="expenses/reset_complete.html"),name="password_reset_complete"),
    path("vi/<int:pk>/danh-muc/",v4.categories,name="v4_categories"),
    path("vi/<int:pk>/danh-muc/<int:item>/sua/",v4.category_edit,name="v4_category_edit"),
    path("vi/<int:pk>/danh-muc/<int:item>/xoa/",v4.category_delete,name="v4_category_delete"),
    path("vi/<int:pk>/giao-dich/<str:kind>/<int:item>/sua/",v4.entry_edit,name="v4_entry_edit"),
    path("vi/<int:pk>/giao-dich/<str:kind>/<int:item>/xoa/",v4.entry_delete,name="v4_entry_delete"),
    path("vi/<int:pk>/roi/",v4.leave_wallet,name="v4_leave"),
    path("vi/<int:pk>/ngan-sach-danh-muc/",v4.budgets,name="v4_budgets"),
    path("vi/<int:pk>/muc-tieu/",v4.goals,name="v4_goals"),
    path("vi/<int:pk>/muc-tieu/<int:item>/dong-gop/",v4.contribute,name="v4_contribute"),
    path("vi/<int:pk>/chat/",v4.chat,name="v4_chat"),
    path("vi/<int:pk>/chat/<int:item>/",v4.chat,name="v4_chat_thread"),
    path("vi/<int:pk>/chat/<int:item>/xoa/",v4.chat_delete,name="v4_chat_delete"),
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
    path("admin/", so_nha_admin.urls),
    path("doc-hoa-don/", doc_hoa_don, name="doc_hoa_don"),
]