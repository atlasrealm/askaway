from django.contrib import admin
from django.utils import timezone
from .models import Question, Response, UserProfile


@admin.action(description='Approve selected questions')
def approve_questions(modeladmin, request, queryset):
    queryset.update(status='approved', reviewed_by=request.user, reviewed_at=timezone.now())


@admin.action(description='Reject selected questions')
def reject_questions(modeladmin, request, queryset):
    queryset.update(status='rejected', reviewed_by=request.user, reviewed_at=timezone.now())


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ['title', 'author', 'answer_type', 'status', 'created_at', 'response_count']
    list_filter = ['status', 'answer_type', 'target_gender', 'created_at']
    search_fields = ['title', 'description', 'author__email']
    readonly_fields = ['created_at', 'updated_at', 'response_count']
    actions = [approve_questions, reject_questions]

    fieldsets = (
        ('Question Details', {
            'fields': ('title', 'description', 'author', 'is_anonymous')
        }),
        ('Answer Configuration', {
            'fields': ('answer_type', 'min_value', 'max_value', 'choice_options', 'max_responses')
        }),
        ('Targeting', {
            'fields': ('target_gender', 'target_age_min', 'target_age_max')
        }),
        ('Moderation', {
            'fields': ('status', 'rejection_reason', 'reviewed_by', 'reviewed_at')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at', 'response_count'),
            'classes': ('collapse',)
        })
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('author', 'reviewed_by')


@admin.register(Response)
class ResponseAdmin(admin.ModelAdmin):
    list_display = ['question', 'respondent', 'answer_value', 'respondent_gender', 'respondent_age', 'created_at']
    list_filter = ['respondent_gender', 'respondent_age', 'created_at']
    search_fields = ['question__title', 'respondent__email']
    readonly_fields = ['created_at']

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('question', 'respondent')


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'age', 'gender', 'country', 'questions_answered', 'reputation_score']
    list_filter = ['gender', 'country', 'age']
    search_fields = ['user__email', 'country']
    readonly_fields = ['created_at', 'updated_at']

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')
