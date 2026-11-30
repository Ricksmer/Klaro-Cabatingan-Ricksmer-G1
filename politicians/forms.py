from datetime import date

from django import forms
from django.core.files.uploadedfile import UploadedFile

from .models import Party, Politician, Position, TermOfOffice

MAX_PHOTO_BYTES = 2 * 1024 * 1024
MAX_TERM_YEARS = 6


class PartyForm(forms.ModelForm):
    class Meta:
        model = Party
        fields = ['name', 'abbreviation']

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise forms.ValidationError('Party name is required.')
        exists = Party.objects.filter(name__iexact=name).exclude(pk=self.instance.pk).exists()
        if exists:
            raise forms.ValidationError('A party with this name already exists.')
        return name

    def clean_abbreviation(self):
        return (self.cleaned_data.get('abbreviation') or '').strip()


class PoliticianForm(forms.ModelForm):
    new_party = forms.CharField(
        label='Or add a new party',
        max_length=100,
        required=False,
        help_text='Leave both party fields blank for an independent.',
    )

    field_order = [
        'first_name',
        'last_name',
        'party',
        'new_party',
        'birth_date',
        'biography',
        'photo',
    ]

    class Meta:
        model = Politician
        fields = ['first_name', 'last_name', 'party', 'birth_date', 'biography', 'photo']
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'biography': forms.Textarea(attrs={'rows': 6}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['party'].empty_label = 'None (independent)'
        self.fields['party'].required = False
        self.fields['photo'].required = False

    def clean_birth_date(self):
        birth_date = self.cleaned_data['birth_date']
        if birth_date >= date.today():
            raise forms.ValidationError('Birth date must be in the past.')
        return birth_date

    def clean_photo(self):
        photo = self.cleaned_data.get('photo')
        if isinstance(photo, UploadedFile) and photo.size > MAX_PHOTO_BYTES:
            raise forms.ValidationError('Photo must be 2 MB or smaller.')
        return photo

    def clean(self):
        cleaned = super().clean()

        party = cleaned.get('party')
        new_party = (cleaned.get('new_party') or '').strip()
        cleaned['new_party'] = new_party
        if party and new_party:
            self.add_error('new_party', 'Choose an existing party or add a new one, not both.')

        first = cleaned.get('first_name')
        last = cleaned.get('last_name')
        birth = cleaned.get('birth_date')
        if first and last and birth:
            duplicate = Politician.objects.filter(
                first_name__iexact=first,
                last_name__iexact=last,
                birth_date=birth,
            ).exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise forms.ValidationError(
                    'A politician with this name and birth date already exists.'
                )
        return cleaned

    def save(self, commit=True):
        politician = super().save(commit=False)
        new_party = self.cleaned_data.get('new_party')
        if new_party:
            politician.party = (
                Party.objects.filter(name__iexact=new_party).first()
                or Party.objects.create(name=new_party)
            )
        if commit:
            politician.save()
        return politician


class TermOfOfficeForm(forms.ModelForm):
    position = forms.ModelChoiceField(
        queryset=Position.objects.all(),
        empty_label='Select a position',
    )
    start_year = forms.IntegerField(label='Start year', min_value=1935, max_value=2100)
    end_year = forms.IntegerField(label='End year', min_value=1935, max_value=2100)

    class Meta:
        model = TermOfOffice
        fields = ['position', 'start_year', 'end_year']

    def clean(self):
        cleaned = super().clean()
        start = cleaned.get('start_year')
        end = cleaned.get('end_year')
        if start is not None and end is not None:
            if end < start:
                self.add_error('end_year', 'End year cannot be before the start year.')
            elif end - start > MAX_TERM_YEARS:
                self.add_error('end_year', f'A term cannot be longer than {MAX_TERM_YEARS} years.')
        return cleaned


class BaseTermOfOfficeFormSet(forms.BaseInlineFormSet):
    def clean(self):
        super().clean()
        active_terms = []
        for form in self.forms:
            if not hasattr(form, 'cleaned_data') or not form.cleaned_data:
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            if form.errors:
                return
            position = form.cleaned_data.get('position')
            start = form.cleaned_data.get('start_year')
            end = form.cleaned_data.get('end_year')
            if position and start is not None and end is not None:
                active_terms.append((position, start, end, form))

        if not active_terms:
            raise forms.ValidationError('Please enter at least one term of office.')

        for idx, (pos_a, start_a, end_a, form_a) in enumerate(active_terms):
            for pos_b, start_b, end_b, _ in active_terms[:idx]:
                if pos_a.pk == pos_b.pk and start_a == start_b:
                    form_a.add_error('start_year', 'Duplicate term start year for the same position.')
                elif start_a < end_b and end_a > start_b:
                    form_a.add_error(
                        'start_year',
                        f'Overlaps with another term ({start_b}–{end_b}) on this profile.',
                    )


TermOfOfficeFormSet = forms.inlineformset_factory(
    Politician,
    TermOfOffice,
    form=TermOfOfficeForm,
    formset=BaseTermOfOfficeFormSet,
    extra=1,
    can_delete=True,
)
