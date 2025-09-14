from django import forms
from django.core.exceptions import ValidationError
from .models import Question, UserProfile


class QuestionForm(forms.ModelForm):
    class Meta:
        model = Question
        fields = [
            'title', 'description', 'answer_type', 'min_value', 'max_value',
            'choice_options', 'target_gender', 'target_age_min', 'target_age_max',
            'is_anonymous', 'max_responses'
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., "Rate my appearance 1-10"'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Provide context and details about your question...',
                'rows': 4
            }),
            'answer_type': forms.Select(attrs={'class': 'form-control'}),
            'min_value': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'max_value': forms.NumberInput(attrs={'class': 'form-control', 'max': 100}),
            'target_gender': forms.Select(attrs={'class': 'form-control'}),
            'target_age_min': forms.NumberInput(attrs={'class': 'form-control', 'min': 13, 'max': 100}),
            'target_age_max': forms.NumberInput(attrs={'class': 'form-control', 'min': 13, 'max': 100}),
            'is_anonymous': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'max_responses': forms.NumberInput(attrs={'class': 'form-control', 'min': 5, 'max': 500}),
        }

    choice_1 = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Option 1'}))
    choice_2 = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Option 2'}))
    choice_3 = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Option 3 (optional)'}))
    choice_4 = forms.CharField(max_length=100, required=False, widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Option 4 (optional)'}))

    def clean(self):
        cleaned_data = super().clean()
        answer_type = cleaned_data.get('answer_type')

        if answer_type in ['scale', 'range']:
            min_val = cleaned_data.get('min_value')
            max_val = cleaned_data.get('max_value')

            if not min_val or not max_val:
                raise ValidationError("Min and max values are required for scale and range questions.")

            if min_val >= max_val:
                raise ValidationError("Min value must be less than max value.")

        elif answer_type == 'multiple_choice':
            choice_1 = cleaned_data.get('choice_1')
            choice_2 = cleaned_data.get('choice_2')

            if not choice_1 or not choice_2:
                raise ValidationError("At least 2 choices are required for multiple choice questions.")

            choices = [choice_1, choice_2]
            if cleaned_data.get('choice_3'):
                choices.append(cleaned_data.get('choice_3'))
            if cleaned_data.get('choice_4'):
                choices.append(cleaned_data.get('choice_4'))

            cleaned_data['choice_options'] = choices

        # Age validation
        age_min = cleaned_data.get('target_age_min')
        age_max = cleaned_data.get('target_age_max')

        if age_min and age_max and age_min > age_max:
            raise ValidationError("Minimum age cannot be greater than maximum age.")

        return cleaned_data


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ['age', 'gender', 'country']
        widgets = {
            'age': forms.NumberInput(attrs={'class': 'form-control', 'min': 13, 'max': 100}),
            'gender': forms.Select(attrs={'class': 'form-control'}),
            'country': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Optional'})
        }


class ResponseForm(forms.Form):
    def __init__(self, *args, question=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question

        if question.answer_type == 'yes_no':
            self.fields['answer'] = forms.ChoiceField(
                choices=[('yes', 'Yes'), ('no', 'No')],
                widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
            )
        elif question.answer_type == 'scale':
            choices = [(str(i), str(i)) for i in range(question.min_value, question.max_value + 1)]
            self.fields['answer'] = forms.ChoiceField(
                choices=choices,
                widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
            )
        elif question.answer_type == 'range':
            self.fields['answer'] = forms.IntegerField(
                min_value=question.min_value,
                max_value=question.max_value,
                widget=forms.NumberInput(attrs={'class': 'form-control'})
            )
        elif question.answer_type == 'multiple_choice':
            choices = [(choice, choice) for choice in question.choice_options]
            self.fields['answer'] = forms.ChoiceField(
                choices=choices,
                widget=forms.RadioSelect(attrs={'class': 'form-check-input'})
            )