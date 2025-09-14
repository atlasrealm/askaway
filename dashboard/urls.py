from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('ask/', views.ask_question, name='ask_question'),
    path('answer/<int:question_id>/', views.answer_question, name='answer_question'),
    path('answer-ajax/<int:question_id>/', views.submit_answer_ajax, name='submit_answer_ajax'),
    path('browse/', views.browse_questions, name='browse_questions'),
    path('skip/<int:question_id>/', views.skip_question, name='skip_question'),
    path('next/', views.next_question, name='next_question'),
    path('profile/', views.profile_setup, name='profile_setup'),
    path('results/<int:question_id>/', views.question_results, name='question_results'),
]