from django import forms


class SupportMessageForm(forms.Form):
    body = forms.CharField(label='پیام شما', max_length=2000, widget=forms.Textarea(attrs={'rows': 3}))
