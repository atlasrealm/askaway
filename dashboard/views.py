from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from .models import Question, Response, UserProfile, SkippedQuestion
from .forms import QuestionForm, ResponseForm, UserProfileForm


@login_required
def dashboard(request):
    # Get user's questions
    user_questions = Question.objects.filter(author=request.user)[:5]

    # Get questions available for answering (approved, not authored by user, not already answered or skipped)
    answered_question_ids = Response.objects.filter(respondent=request.user).values_list('question_id', flat=True)
    skipped_question_ids = SkippedQuestion.objects.filter(user=request.user).values_list('question_id', flat=True)

    available_questions = Question.objects.filter(
        status='approved'
    ).exclude(
        author=request.user
    ).exclude(
        id__in=answered_question_ids
    ).exclude(
        id__in=skipped_question_ids
    )[:5]

    # Get user profile or create one
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    context = {
        'user': request.user,
        'user_questions': user_questions,
        'available_questions': available_questions,
        'profile': profile,
    }
    return render(request, 'dashboard/dashboard.html', context)


@login_required
def ask_question(request):
    # Get or create user profile
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    # If user doesn't have enough credits, show the page with explanation
    if not profile.can_ask_questions:
        return render(request, 'dashboard/ask_question.html', {
            'profile': profile,
            'needs_credits': True
        })

    # User has enough credits, handle form submission
    if request.method == 'POST':
        form = QuestionForm(request.POST)
        if form.is_valid():
            # Spend the credits
            if profile.spend_question_credits():
                question = form.save(commit=False)
                question.author = request.user
                question.save()
                return redirect('dashboard:dashboard')
            else:
                return redirect('dashboard:ask_question')
    else:
        form = QuestionForm()

    return render(request, 'dashboard/ask_question.html', {
        'form': form,
        'profile': profile,
        'needs_credits': False
    })


@login_required
def answer_question(request, question_id):
    question = get_object_or_404(Question, id=question_id, status='approved')

    # Check if user already answered
    if Response.objects.filter(question=question, respondent=request.user).exists():
        return redirect('dashboard:dashboard')

    # Get or create user profile
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    # Check targeting criteria (only if profile data exists)
    if question.target_gender != 'any' and profile.gender and profile.gender != question.target_gender:
        return redirect('dashboard:dashboard')

    if question.target_age_min and profile.age and profile.age < question.target_age_min:
        return redirect('dashboard:dashboard')

    if question.target_age_max and profile.age and profile.age > question.target_age_max:
        return redirect('dashboard:dashboard')

    if request.method == 'POST':
        form = ResponseForm(request.POST, question=question)
        if form.is_valid():
            # Create response
            response = Response.objects.create(
                question=question,
                respondent=request.user,
                answer_value=form.cleaned_data['answer'],
                respondent_age=profile.age,
                respondent_gender=profile.gender
            )

            # Update user's answered count and add question credit
            profile.questions_answered += 1
            profile.reputation_score += 1
            profile.add_question_credit()
            profile.save()

            return redirect('dashboard:dashboard')
    else:
        form = ResponseForm(question=question)

    return render(request, 'dashboard/answer_question.html', {
        'question': question,
        'form': form
    })


@login_required
def profile_setup(request):
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            return redirect('dashboard:dashboard')
    else:
        form = UserProfileForm(instance=profile)

    return render(request, 'dashboard/profile_setup.html', {'form': form})


@login_required
def question_results(request, question_id):
    question = get_object_or_404(Question, id=question_id, author=request.user)
    responses = Response.objects.filter(question=question)

    # Basic analytics
    total_responses = responses.count()

    if question.answer_type == 'yes_no':
        yes_count = responses.filter(answer_value='yes').count()
        no_count = responses.filter(answer_value='no').count()
        analytics = {
            'yes_count': yes_count,
            'no_count': no_count,
            'yes_percentage': (yes_count / total_responses * 100) if total_responses else 0,
            'no_percentage': (no_count / total_responses * 100) if total_responses else 0,
        }
    elif question.answer_type in ['scale', 'range']:
        answer_values = [int(r.answer_value) for r in responses]
        if answer_values:
            analytics = {
                'average': sum(answer_values) / len(answer_values),
                'min': min(answer_values),
                'max': max(answer_values),
            }
        else:
            analytics = {}
    elif question.answer_type == 'multiple_choice':
        choice_counts = {}
        for choice in question.choice_options:
            choice_counts[choice] = responses.filter(answer_value=choice).count()
        analytics = choice_counts
    else:
        analytics = {}

    return render(request, 'dashboard/question_results.html', {
        'question': question,
        'responses': responses,
        'total_responses': total_responses,
        'analytics': analytics,
    })


@login_required
def browse_questions(request):
    # Get or create user profile
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    # Get questions user has already answered or skipped
    answered_question_ids = Response.objects.filter(respondent=request.user).values_list('question_id', flat=True)
    skipped_question_ids = SkippedQuestion.objects.filter(user=request.user).values_list('question_id', flat=True)

    # Filter questions based on targeting criteria
    available_questions = Question.objects.filter(
        status='approved'
    ).exclude(
        author=request.user
    ).exclude(
        id__in=answered_question_ids
    ).exclude(
        id__in=skipped_question_ids
    )

    # Apply demographic filtering (only if profile data exists)
    if profile.gender and profile.gender != 'prefer_not_to_say':
        available_questions = available_questions.filter(
            Q(target_gender='any') | Q(target_gender=profile.gender)
        )
    else:
        # If no gender info, show only questions that don't target specific genders
        available_questions = available_questions.filter(target_gender='any')

    if profile.age:
        available_questions = available_questions.filter(
            Q(target_age_min__isnull=True) | Q(target_age_min__lte=profile.age)
        ).filter(
            Q(target_age_max__isnull=True) | Q(target_age_max__gte=profile.age)
        )
    else:
        # If no age info, show only questions that don't target specific ages
        available_questions = available_questions.filter(
            target_age_min__isnull=True,
            target_age_max__isnull=True
        )

    # Get questions for Tinder-style interface (no pagination needed)
    questions = available_questions.order_by('-created_at')[:20]  # Limit to 20 for performance

    # Create forms for each question
    question_forms = []
    for question in questions:
        form = ResponseForm(question=question)
        question_forms.append({
            'question': question,
            'form': form
        })

    return render(request, 'dashboard/browse_questions.html', {
        'question_forms': question_forms,
        'questions': questions,  # Keep for backward compatibility
        'profile': profile,
    })


@login_required
def skip_question(request, question_id):
    question = get_object_or_404(Question, id=question_id, status='approved')

    # Check if user already answered
    if Response.objects.filter(question=question, respondent=request.user).exists():
        return redirect('dashboard:browse_questions')

    # Create skip record (or ignore if already exists)
    SkippedQuestion.objects.get_or_create(user=request.user, question=question)

    # Return to where they came from
    next_url = request.GET.get('next', 'dashboard:browse_questions')
    return redirect(next_url)


@login_required
@require_POST
def submit_answer_ajax(request, question_id):
    """Handle AJAX form submissions for Tinder-style interface"""
    question = get_object_or_404(Question, id=question_id, status='approved')

    # Check if user already answered
    if Response.objects.filter(question=question, respondent=request.user).exists():
        return JsonResponse({'success': False, 'error': 'Already answered'})

    # Get or create user profile
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    # Check targeting criteria
    if question.target_gender != 'any' and profile.gender and profile.gender != question.target_gender:
        return JsonResponse({'success': False, 'error': 'Not eligible'})

    if question.target_age_min and profile.age and profile.age < question.target_age_min:
        return JsonResponse({'success': False, 'error': 'Not eligible'})

    if question.target_age_max and profile.age and profile.age > question.target_age_max:
        return JsonResponse({'success': False, 'error': 'Not eligible'})

    form = ResponseForm(request.POST, question=question)
    if form.is_valid():
        # Create response
        response = Response.objects.create(
            question=question,
            respondent=request.user,
            answer_value=form.cleaned_data['answer'],
            respondent_age=profile.age,
            respondent_gender=profile.gender
        )

        # Update user's answered count and add question credit
        profile.questions_answered += 1
        profile.reputation_score += 1
        profile.add_question_credit()
        profile.save()

        return JsonResponse({'success': True})
    else:
        return JsonResponse({'success': False, 'error': 'Invalid form data'})


@login_required
def next_question(request):
    """Get the next available question for the user to answer"""
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        profile = UserProfile.objects.create(user=request.user)

    # Get questions user has already answered or skipped
    answered_question_ids = Response.objects.filter(respondent=request.user).values_list('question_id', flat=True)
    skipped_question_ids = SkippedQuestion.objects.filter(user=request.user).values_list('question_id', flat=True)

    # Find next available question
    next_question = Question.objects.filter(
        status='approved'
    ).exclude(
        author=request.user
    ).exclude(
        id__in=answered_question_ids
    ).exclude(
        id__in=skipped_question_ids
    )

    # Apply demographic filtering (only if profile data exists)
    if profile.gender and profile.gender != 'prefer_not_to_say':
        next_question = next_question.filter(
            Q(target_gender='any') | Q(target_gender=profile.gender)
        )
    else:
        # If no gender info, show only questions that don't target specific genders
        next_question = next_question.filter(target_gender='any')

    if profile.age:
        next_question = next_question.filter(
            Q(target_age_min__isnull=True) | Q(target_age_min__lte=profile.age)
        ).filter(
            Q(target_age_max__isnull=True) | Q(target_age_max__gte=profile.age)
        )
    else:
        # If no age info, show only questions that don't target specific ages
        next_question = next_question.filter(
            target_age_min__isnull=True,
            target_age_max__isnull=True
        )

    next_question = next_question.first()

    if next_question:
        return redirect('dashboard:answer_question', question_id=next_question.id)
    else:
        return redirect('dashboard:dashboard')
