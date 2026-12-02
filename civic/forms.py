from django import forms

from politicians.models import Politician

from .models import (
    Article,
    ArticleSource,
    Claim,
    ClaimSource,
    ContentStatus,
    Correction,
    DictionaryTerm,
    Source,
)


class SourceForm(forms.ModelForm):
    class Meta:
        model = Source
        fields = ['title', 'url']
        widgets = {
            'url': forms.URLInput(attrs={'placeholder': 'https://www.officialgazette.gov.ph/...'}),
        }

    def clean_title(self):
        title = ' '.join((self.cleaned_data.get('title') or '').split())
        if len(title) < 3:
            raise forms.ValidationError('Source title must be at least 3 characters long.')
        return title

    def clean_url(self):
        url = (self.cleaned_data.get('url') or '').strip()
        exists = Source.objects.filter(url__iexact=url).exclude(pk=self.instance.pk).exists()
        if exists:
            raise forms.ValidationError('A source with this URL is already recorded.')
        return url


class ArticleForm(forms.ModelForm):
    sources = forms.ModelMultipleChoiceField(
        queryset=Source.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text='Attach at least one verified source before setting status to Published (BR-11).',
    )

    class Meta:
        model = Article
        fields = ['title', 'summary', 'status', 'sources']
        widgets = {
            'summary': forms.Textarea(attrs={'rows': 6}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['sources'].queryset = Source.objects.all()
        if self.instance and self.instance.pk:
            self.fields['sources'].initial = list(
                ArticleSource.objects.filter(article=self.instance).values_list('source_id', flat=True)
            )

    def clean_title(self):
        title = ' '.join((self.cleaned_data.get('title') or '').split())
        if len(title) < 5:
            raise forms.ValidationError('Headline must be at least 5 characters long.')
        return title

    def clean_summary(self):
        summary = (self.cleaned_data.get('summary') or '').strip()
        if len(summary) < 20:
            raise forms.ValidationError('Summary must be at least 20 characters long.')
        return summary

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')
        sources = cleaned.get('sources')
        if status == ContentStatus.PUBLISHED and (not sources or len(sources) == 0):
            self.add_error(
                'status',
                'A news entry cannot be published unless at least one source is linked.',
            )
        return cleaned

    def save(self, commit=True):
        article = super().save(commit=False)
        if commit:
            article.save()
            self._sync_sources(article)
        return article

    def _sync_sources(self, article):
        selected_ids = {s.pk for s in self.cleaned_data.get('sources', [])}
        ArticleSource.objects.filter(article=article).exclude(source_id__in=selected_ids).delete()
        existing_ids = set(
            ArticleSource.objects.filter(article=article).values_list('source_id', flat=True)
        )
        for src_id in selected_ids - existing_ids:
            ArticleSource.objects.create(article=article, source_id=src_id)


class DictionaryTermForm(forms.ModelForm):
    class Meta:
        model = DictionaryTerm
        fields = ['term', 'definition', 'status']
        widgets = {
            'definition': forms.Textarea(attrs={'rows': 5}),
        }

    def clean_term(self):
        term = ' '.join((self.cleaned_data.get('term') or '').split())
        if len(term) < 2:
            raise forms.ValidationError('Term must be at least 2 characters long.')
        exists = DictionaryTerm.objects.filter(term__iexact=term).exclude(pk=self.instance.pk).exists()
        if exists:
            raise forms.ValidationError('This dictionary term already exists.')
        return term

    def clean_definition(self):
        definition = (self.cleaned_data.get('definition') or '').strip()
        if len(definition) < 15:
            raise forms.ValidationError('Definition must be at least 15 characters long.')
        return definition


class ClaimForm(forms.ModelForm):
    politician = forms.ModelChoiceField(
        queryset=Politician.objects.all(),
        empty_label='Select a politician',
    )

    class Meta:
        model = Claim
        fields = ['politician', 'claim_text', 'status']
        widgets = {
            'claim_text': forms.Textarea(attrs={'rows': 4}),
        }

    def clean_claim_text(self):
        text = (self.cleaned_data.get('claim_text') or '').strip()
        if len(text) < 15:
            raise forms.ValidationError('Claim text must be at least 15 characters long.')
        return text


class ClaimSourceForm(forms.ModelForm):
    source = forms.ModelChoiceField(
        queryset=Source.objects.all(),
        empty_label='Select a source',
    )

    class Meta:
        model = ClaimSource
        fields = ['source', 'relationship']


class BaseClaimSourceFormSet(forms.BaseInlineFormSet):
    def __init__(self, *args, require_source=False, **kwargs):
        self.require_source = require_source
        super().__init__(*args, **kwargs)

    def clean(self):
        super().clean()
        seen_sources = set()
        active_count = 0
        for form in self.forms:
            if not hasattr(form, 'cleaned_data') or not form.cleaned_data:
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            if form.errors:
                return
            source = form.cleaned_data.get('source')
            relationship = form.cleaned_data.get('relationship')
            if source and relationship:
                if source.pk in seen_sources:
                    form.add_error('source', 'Each source can only be linked once per claim.')
                else:
                    seen_sources.add(source.pk)
                    active_count += 1
        if self.require_source and active_count == 0:
            raise forms.ValidationError(
                'At least one supporting or conflicting source must be linked before publishing a claim.'
            )


ClaimSourceFormSet = forms.inlineformset_factory(
    Claim,
    ClaimSource,
    form=ClaimSourceForm,
    formset=BaseClaimSourceFormSet,
    extra=1,
    can_delete=True,
)


class CorrectionForm(forms.ModelForm):
    politician = forms.ModelChoiceField(
        queryset=Politician.objects.all(),
        required=False,
        empty_label='— None —',
    )
    article = forms.ModelChoiceField(
        queryset=Article.objects.all(),
        required=False,
        empty_label='— None —',
        label='News entry',
    )
    term = forms.ModelChoiceField(
        queryset=DictionaryTerm.objects.all(),
        required=False,
        empty_label='— None —',
        label='Dictionary term',
    )
    claim = forms.ModelChoiceField(
        queryset=Claim.objects.select_related('politician'),
        required=False,
        empty_label='— None —',
    )

    class Meta:
        model = Correction
        fields = ['politician', 'article', 'term', 'claim', 'description']
        widgets = {
            'description': forms.Textarea(
                attrs={
                    'rows': 5,
                    'placeholder': 'Describe the factual issue, source update, or edit needed...',
                }
            ),
        }

    def clean_description(self):
        desc = (self.cleaned_data.get('description') or '').strip()
        if len(desc) < 10:
            raise forms.ValidationError('Correction description must be at least 10 characters long.')
        return desc

    def clean(self):
        cleaned = super().clean()
        selected = [
            name
            for name in ('politician', 'article', 'term', 'claim')
            if cleaned.get(name) is not None
        ]
        if len(selected) != 1:
            raise forms.ValidationError(
                'A correction must target exactly one record: choose a Politician, News entry, Dictionary term, or Claim (BR-22).'
            )
        return cleaned
