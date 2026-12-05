from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import ClassSession, Listing, Share, User


def style_fields(form):
    for field in form.fields.values():
        widget = field.widget
        if isinstance(widget, forms.CheckboxInput):
            widget.attrs['class'] = 'check'
        elif isinstance(widget, (forms.FileInput, forms.ClearableFileInput)):
            widget.attrs['class'] = 'file-field'
        else:
            widget.attrs['class'] = 'field'


class MyUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ['name', 'username', 'email', 'school', 'course', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['name'].label = 'Name'
        self.fields['username'].label = 'Username'
        self.fields['email'].label = 'Email'
        self.fields['email'].required = True
        self.fields['school'].label = 'School'
        self.fields['school'].required = False
        self.fields['course'].label = 'Course'
        self.fields['course'].required = False
        self.fields['password1'].label = 'Password'
        self.fields['password2'].label = 'Confirm password'
        style_fields(self)


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['avatar', 'name', 'username', 'email', 'school', 'course', 'bio']
        labels = {
            'avatar': 'Photo',
            'name': 'Name',
            'username': 'Username',
            'email': 'Email',
            'school': 'School',
            'course': 'Course',
            'bio': 'Bio',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['bio'].widget.attrs['rows'] = 4
        self.fields['avatar'].widget.attrs['accept'] = 'image/*'
        style_fields(self)


class RoomForm(forms.Form):
    topic = forms.CharField(
        label='Topic',
        max_length=200,
        widget=forms.TextInput(attrs={'list': 'topic-list'}),
    )
    name = forms.CharField(label='Room name', max_length=200)
    module_code = forms.CharField(label='Module code', max_length=40, required=False)
    school = forms.CharField(label='School', max_length=200, required=False)
    description = forms.CharField(label='Description', required=False, widget=forms.Textarea)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['description'].widget.attrs['rows'] = 4
        style_fields(self)


class ClassForm(forms.Form):
    title = forms.CharField(label='Title', max_length=200)
    starts_at = forms.DateTimeField(
        label='Starts',
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
    )
    kind = forms.ChoiceField(
        label='Class type',
        choices=ClassSession.KIND_CHOICES,
        help_text='A tutor class answers questions on this page. With no API key the replies are prepared examples.',
    )
    meeting_link = forms.URLField(label='Meeting link', required=False)
    content = forms.CharField(
        label='In-room notes',
        required=False,
        widget=forms.Textarea,
        help_text='Shown on the room page for an in-room class',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['content'].widget.attrs['rows'] = 4
        style_fields(self)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('kind') == ClassSession.LINK and not cleaned.get('meeting_link'):
            self.add_error('meeting_link', 'Add the meeting link')
        return cleaned


class ShareForm(forms.Form):
    kind = forms.ChoiceField(label='Kind', choices=Share.KIND_CHOICES)
    title = forms.CharField(label='Title', max_length=200)
    description = forms.CharField(label='Description', required=False, widget=forms.Textarea)
    link = forms.URLField(label='Link', required=False)
    file = forms.FileField(label='File', required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['description'].widget.attrs['rows'] = 3
        style_fields(self)

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('file') and not cleaned.get('link'):
            raise forms.ValidationError('Add a file or a link')
        return cleaned


class TeammateForm(forms.Form):
    title = forms.CharField(label='Title', max_length=200)
    course = forms.CharField(label='Course', max_length=200, required=False)
    school = forms.CharField(label='School', max_length=200, required=False)
    detail = forms.CharField(label='What you need', widget=forms.Textarea)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['detail'].widget.attrs['rows'] = 4
        style_fields(self)


class ListingForm(forms.Form):
    title = forms.CharField(label='Title', max_length=200)
    price = forms.DecimalField(
        label='Price in rands',
        min_value=0,
        max_digits=8,
        decimal_places=2,
    )
    condition = forms.ChoiceField(label='Condition', choices=Listing.CONDITION_CHOICES)
    description = forms.CharField(label='Description', required=False, widget=forms.Textarea)
    contact = forms.CharField(
        label='Contact',
        max_length=200,
        help_text='Phone, email or WhatsApp. StudyChommie does not take payment or card details.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['description'].widget.attrs['rows'] = 4
        style_fields(self)


class ClassroomForm(forms.Form):
    module_code = forms.CharField(label='Module code', max_length=40)
    module_name = forms.CharField(label='Module name', max_length=200)
    school = forms.CharField(label='School', max_length=200, required=False)
    syllabus = forms.CharField(
        label='Curriculum',
        required=False,
        widget=forms.Textarea,
        help_text='Paste the syllabus, or upload a text file below',
    )
    syllabus_file = forms.FileField(label='Syllabus file', required=False)
    exam_format = forms.CharField(
        label='Exam format',
        widget=forms.Textarea,
        help_text='Sections, mark split, question types and duration',
    )
    books = forms.CharField(
        label='Recommended books',
        widget=forms.Textarea,
        help_text='Titles and the chapters or notes to use',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['syllabus'].widget.attrs['rows'] = 6
        self.fields['exam_format'].widget.attrs['rows'] = 4
        self.fields['books'].widget.attrs['rows'] = 3
        style_fields(self)

    def clean(self):
        cleaned = super().clean()
        if not (cleaned.get('syllabus') or '').strip() and not cleaned.get('syllabus_file'):
            self.add_error('syllabus', 'Paste a syllabus or upload a file')
        return cleaned
