from datetime import date
from pathlib import Path

from django import forms
from django.core.files.uploadedfile import UploadedFile

from civic.models import PoliticianSource, Source

from .models import Party, Politician, Position, TermOfOffice

MAX_PHOTO_BYTES = 2 * 1024 * 1024
MAX_TERM_YEARS = 6
ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_IMAGE_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
SINGLE_HOLDER_OFFICES = {'President', 'Vice President'}
MIN_AGE_BY_POSITION = {
    'President': 40,
    'Vice President': 40,
    'Senator': 35,
}


def validate_uploaded_image(photo):
    if not isinstance(photo, UploadedFile):
        return photo
    if photo.size > MAX_PHOTO_BYTES:
        raise forms.ValidationError('Photo must be 2 MB or smaller.')
    ext = Path(photo.name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise forms.ValidationError('Upload a JPG, PNG, or WEBP image.')
    content_type = getattr(photo, 'content_type', None)
    if content_type and content_type not in ALLOWED_IMAGE_CONTENT_TYPES:
        raise forms.ValidationError('Upload a valid JPG, PNG, or WEBP image file.')
    return photo


class PartyForm(forms.ModelForm):
    class Meta:
        model = Party
        fields = ['name', 'abbreviation']

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if len(name) < 2:
            raise forms.ValidationError('Party name must be at least 2 characters long.')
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
    status = forms.ChoiceField(
        choices=Politician.Status.choices,
        required=False,
        initial=Politician.Status.DRAFT,
        help_text='Only Published profiles are visible to citizens. Publishing requires at least one linked source.',
    )
    sources = forms.ModelMultipleChoiceField(
        queryset=Source.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text='Select one or more verified sources supporting this profile (required before publishing).',
    )

    field_order = [
        'first_name',
        'last_name',
        'party',
        'new_party',
        'birth_date',
        'biography',
        'photo',
        'status',
        'sources',
    ]

    class Meta:
        model = Politician
        fields = ['first_name', 'last_name', 'party', 'birth_date', 'biography', 'photo', 'status']
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'biography': forms.Textarea(attrs={'rows': 6}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['party'].empty_label = 'None (independent)'
        self.fields['party'].required = False
        self.fields['photo'].required = False
        self.fields['sources'].queryset = Source.objects.all()
        if self.instance and self.instance.pk:
            self.fields['status'].initial = self.instance.status
            self.fields['sources'].initial = list(
                PoliticianSource.objects.filter(politician=self.instance).values_list('source_id', flat=True)
            )
        else:
            self.fields['status'].initial = Politician.Status.DRAFT

    def clean_first_name(self):
        value = ' '.join((self.cleaned_data.get('first_name') or '').split())
        if len(value) < 2:
            raise forms.ValidationError('First name must be at least 2 characters long.')
        return value

    def clean_last_name(self):
        value = ' '.join((self.cleaned_data.get('last_name') or '').split())
        if len(value) < 2:
            raise forms.ValidationError('Last name must be at least 2 characters long.')
        return value

    def clean_biography(self):
        value = (self.cleaned_data.get('biography') or '').strip()
        if len(value) < 20:
            raise forms.ValidationError('Biography must be at least 20 characters long.')
        return value

    def clean_birth_date(self):
        birth_date = self.cleaned_data['birth_date']
        if birth_date >= date.today():
            raise forms.ValidationError('Birth date must be in the past.')
        if birth_date < date(1900, 1, 1):
            raise forms.ValidationError('Birth date must be in or after 1900.')
        return birth_date

    def clean_photo(self):
        return validate_uploaded_image(self.cleaned_data.get('photo'))

    def clean(self):
        cleaned = super().clean()

        party = cleaned.get('party')
        new_party = ' '.join((cleaned.get('new_party') or '').split())
        cleaned['new_party'] = new_party
        if party and new_party:
            self.add_error('new_party', 'Choose an existing party or add a new one, not both.')
        elif new_party and len(new_party) < 2:
            self.add_error('new_party', 'Party name must be at least 2 characters long.')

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

        status = cleaned.get('status') or (
            self.instance.status if self.instance and self.instance.pk else Politician.Status.DRAFT
        )
        cleaned['status'] = status
        sources = cleaned.get('sources')
        if status == Politician.Status.PUBLISHED and (not sources or len(sources) == 0):
            self.add_error(
                'status',
                'At least one verified source must be linked before publishing a politician profile.',
            )
        return cleaned

    def save(self, commit=True):
        politician = super().save(commit=False)
        politician.status = self.cleaned_data.get('status') or Politician.Status.DRAFT
        new_party = self.cleaned_data.get('new_party')
        if new_party:
            politician.party = (
                Party.objects.filter(name__iexact=new_party).first()
                or Party.objects.create(name=new_party)
            )
        if commit:
            politician.save()
            self._sync_sources(politician)
        return politician

    def _sync_sources(self, politician):
        if 'sources' not in self.cleaned_data:
            return
        selected_ids = {s.pk for s in self.cleaned_data['sources']}
        PoliticianSource.objects.filter(politician=politician).exclude(source_id__in=selected_ids).delete()
        existing_ids = set(
            PoliticianSource.objects.filter(politician=politician).values_list('source_id', flat=True)
        )
        for src_id in selected_ids - existing_ids:
            PoliticianSource.objects.create(politician=politician, source_id=src_id)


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

    def clean_start_year(self):
        start = self.cleaned_data['start_year']
        max_start = date.today().year + 1
        if start > max_start:
            raise forms.ValidationError(f'Start year cannot be later than {max_start}.')
        return start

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
    def __init__(self, *args, birth_date=None, **kwargs):
        self.birth_date = birth_date
        super().__init__(*args, **kwargs)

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

        birth_date = self.birth_date or getattr(self.instance, 'birth_date', None)

        for idx, (pos_a, start_a, end_a, form_a) in enumerate(active_terms):
            min_age = MIN_AGE_BY_POSITION.get(pos_a.name)
            if birth_date and min_age and (start_a - birth_date.year) < min_age:
                form_a.add_error(
                    'start_year',
                    f'A {pos_a.name} must be at least {min_age} years old by the term start year.',
                )

            if pos_a.name in SINGLE_HOLDER_OFFICES:
                conflict = (
                    TermOfOffice.objects.select_related('politician')
                    .filter(
                        position=pos_a,
                        start_year__lt=end_a,
                        end_year__gt=start_a,
                    )
                    .exclude(politician_id=self.instance.pk)
                    .first()
                )
                if conflict:
                    form_a.add_error(
                        'start_year',
                        f'{conflict.politician.full_name} is already recorded as {pos_a.name} '
                        f'for {conflict.start_year}–{conflict.end_year}.',
                    )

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
