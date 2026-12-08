from django.urls import path
from . import api
urlpatterns=[
    path("wallets/<int:pk>/transactions/",api.transactions,name="api_transactions"),
    path("wallets/<int:pk>/transactions/<str:kind>/<int:item>/",api.detail,name="api_transaction"),
    path("wallets/<int:pk>/ai/classify/",api.classify_api,name="api_classify"),
    path("wallets/<int:pk>/reports/summary/",api.summary,name="api_summary"),
    path("wallets/<int:pk>/chat/sessions/",api.chat_api,name="api_chat"),
    path("wallets/<int:pk>/chat/sessions/<int:item>/messages/",api.chat_messages,name="api_messages"),
]
