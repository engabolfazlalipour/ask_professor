from django import forms

from accounts.models import User

from .models import Category
from .validators import validate_attachment


class TicketForm(forms.Form):
    professor = forms.ModelChoiceField(queryset=User.objects.none(), label='استاد', empty_label='استاد را انتخاب کنید')
    category = forms.ModelChoiceField(queryset=Category.objects.none(), label='دسته‌بندی', empty_label='دسته‌بندی را انتخاب کنید')
    subject = forms.CharField(label='موضوع', max_length=200)
    body = forms.CharField(label='متن تیکت', max_length=5000, widget=forms.Textarea(attrs={'rows': 7}))
    attachment = forms.FileField(label='پیوست (اختیاری)', required=False, validators=[validate_attachment])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['professor'].queryset = User.objects.filter(role=User.PROFESSOR, is_approved=True, is_active=True)
        self.fields['professor'].label_from_instance = lambda u: u.display_name
        self.fields['category'].queryset = Category.objects.filter(is_active=True)


class MessageForm(forms.Form):
    body = forms.CharField(label='پیام شما', max_length=5000, widget=forms.Textarea(attrs={'rows': 4}))
    attachment = forms.FileField(label='پیوست (اختیاری)', required=False, validators=[validate_attachment])


class ProfessorTicketForm(forms.Form):
    """استاد گفتگوی جدید با یک دانشجو شروع می‌کند."""
    student = forms.ModelChoiceField(queryset=User.objects.none(), label='دانشجو', empty_label='دانشجو را انتخاب کنید')
    category = forms.ModelChoiceField(queryset=Category.objects.none(), label='دسته‌بندی', empty_label='دسته‌بندی را انتخاب کنید')
    subject = forms.CharField(label='موضوع', max_length=200)
    body = forms.CharField(label='متن پیام', max_length=5000, widget=forms.Textarea(attrs={'rows': 7}))
    attachment = forms.FileField(label='پیوست (اختیاری)', required=False, validators=[validate_attachment])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = (User.objects.filter(role=User.STUDENT, is_active=True)
                                           .exclude(is_superuser=True).order_by('first_name', 'last_name', 'username'))
        self.fields['student'].label_from_instance = lambda u: f'{u.display_name} ({u.username})'
        self.fields['category'].queryset = Category.objects.filter(is_active=True)

