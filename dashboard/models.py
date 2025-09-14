from django.db import models
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator

User = get_user_model()


class Question(models.Model):
    ANSWER_TYPE_CHOICES = [
        ('scale', 'Rating Scale (1-10)'),
        ('yes_no', 'Yes/No'),
        ('multiple_choice', 'Multiple Choice'),
        ('range', 'Number Range'),
    ]

    STATUS_CHOICES = [
        ('pending', 'Pending Review'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='questions')
    title = models.CharField(max_length=200)
    description = models.TextField(max_length=500, help_text="Provide context for your question")

    # Answer type configuration
    answer_type = models.CharField(max_length=20, choices=ANSWER_TYPE_CHOICES)

    # For scale and range types
    min_value = models.IntegerField(null=True, blank=True, validators=[MinValueValidator(1)])
    max_value = models.IntegerField(null=True, blank=True, validators=[MaxValueValidator(100)])

    # For multiple choice
    choice_options = models.JSONField(null=True, blank=True, help_text="List of choices for multiple choice questions")

    # Targeting criteria
    target_gender = models.CharField(max_length=20, choices=[
        ('any', 'Any'),
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
    ], default='any')

    target_age_min = models.IntegerField(null=True, blank=True, validators=[MinValueValidator(13), MaxValueValidator(100)])
    target_age_max = models.IntegerField(null=True, blank=True, validators=[MinValueValidator(13), MaxValueValidator(100)])

    # Moderation
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    rejection_reason = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='reviewed_questions')
    reviewed_at = models.DateTimeField(null=True, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_anonymous = models.BooleanField(default=False)
    max_responses = models.IntegerField(default=50, validators=[MinValueValidator(5), MaxValueValidator(500)])

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def response_count(self):
        return self.responses.count()

    @property
    def is_complete(self):
        return self.response_count >= self.max_responses


class Response(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='responses')
    respondent = models.ForeignKey(User, on_delete=models.CASCADE, related_name='responses')

    # Answer data
    answer_value = models.CharField(max_length=200)  # Stores the actual answer

    # Respondent demographics (captured at time of response)
    respondent_age = models.IntegerField(null=True, blank=True)
    respondent_gender = models.CharField(max_length=20, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['question', 'respondent']
        ordering = ['-created_at']

    def __str__(self):
        return f"Response to '{self.question.title}' by {self.respondent.email}"


class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')

    # Demographics
    age = models.IntegerField(null=True, blank=True, validators=[MinValueValidator(13), MaxValueValidator(100)])
    gender = models.CharField(max_length=20, choices=[
        ('male', 'Male'),
        ('female', 'Female'),
        ('other', 'Other'),
        ('prefer_not_to_say', 'Prefer not to say'),
    ], null=True, blank=True)

    # Location (optional)
    country = models.CharField(max_length=100, blank=True)

    # Engagement
    questions_answered = models.IntegerField(default=0)
    question_credits = models.IntegerField(default=0)  # Credits earned for asking questions
    reputation_score = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile for {self.user.email}"

    @property
    def can_ask_questions(self):
        """Check if user has earned enough credits to ask a question"""
        return self.question_credits >= 5

    @property
    def credits_needed(self):
        """How many more questions user needs to answer before they can ask"""
        needed = max(0, 5 - self.question_credits)
        return needed

    @property
    def credits_progress_percentage(self):
        """Percentage progress towards earning ask privileges (0-100)"""
        return min(100, (self.question_credits / 5) * 100)

    def spend_question_credits(self):
        """Spend 5 credits to ask a question"""
        if self.question_credits >= 5:
            self.question_credits -= 5
            self.save()
            return True
        return False

    def add_question_credit(self):
        """Add 1 credit for answering a question"""
        self.question_credits += 1
        self.save()


class SkippedQuestion(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='skipped_questions')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    skipped_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'question']

    def __str__(self):
        return f"{self.user.email} skipped '{self.question.title}'"
