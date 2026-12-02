from datetime import date

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from politicians.models import Party, Politician, Position, TermOfOffice

from .models import (
    Article,
    ArticleSource,
    Bookmark,
    Claim,
    ClaimSource,
    ContentStatus,
    Correction,
    DictionaryTerm,
    PoliticianSource,
    Source,
)


class CivicFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pos_senator, _ = Position.objects.get_or_create(name='Senator', defaults={'rank': 3})
        cls.party_np = Party.objects.create(name='Nacionalista Party', abbreviation='NP')

        cls.admin = User.objects.create_user(
            username='civic_admin',
            email='civic_admin@klaro.ph',
            password='StrongPassword123!',
            first_name='Admin',
            last_name='User',
            role=User.Role.ADMIN,
        )
        cls.editor_a = User.objects.create_user(
            username='civic_editor_a',
            email='civic_editor_a@klaro.ph',
            password='StrongPassword123!',
            first_name='Elena',
            last_name='Santos',
            role=User.Role.EDITOR,
        )
        cls.editor_b = User.objects.create_user(
            username='civic_editor_b',
            email='civic_editor_b@klaro.ph',
            password='StrongPassword123!',
            first_name='Marco',
            last_name='Reyes',
            role=User.Role.EDITOR,
        )
        cls.citizen = User.objects.create_user(
            username='civic_citizen',
            email='civic_citizen@klaro.ph',
            password='StrongPassword123!',
            first_name='Juan',
            last_name='Dela Cruz',
            role=User.Role.CITIZEN,
        )

        cls.source_1 = Source.objects.create(
            title='Official Gazette',
            url='https://www.officialgazette.gov.ph/test-1',
            created_by=cls.editor_a,
        )
        cls.source_2 = Source.objects.create(
            title='COA Annual Report',
            url='https://www.coa.gov.ph/test-2',
            created_by=cls.editor_a,
        )

        cls.politician = Politician.objects.create(
            first_name='Risa',
            last_name='Hontiveros',
            party=cls.party_np,
            birth_date=date(1966, 2, 24),
            biography='Two-term Philippine Senator known for healthcare and social protection laws.',
            status=Politician.Status.PUBLISHED,
            created_by=cls.editor_a,
        )
        TermOfOffice.objects.create(
            politician=cls.politician,
            position=cls.pos_senator,
            start_year=2022,
            end_year=2028,
        )
        PoliticianSource.objects.create(politician=cls.politician, source=cls.source_1)

    # 1. Security: all civic endpoints require login
    def test_civic_views_require_login(self):
        urls = [
            reverse('civic:source_list'),
            reverse('civic:article_list'),
            reverse('civic:article_manage'),
            reverse('civic:dictionary_list'),
            reverse('civic:dictionary_manage'),
            reverse('civic:claim_list'),
            reverse('civic:claim_manage'),
        ]
        for url in urls:
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertEqual(res.status_code, 302)
                self.assertIn(reverse('accounts:login'), res.url)

    # 2. Security: citizens cannot access management routes
    def test_citizen_blocked_from_civic_management(self):
        self.client.force_login(self.citizen)
        for url in [
            reverse('civic:source_list'),
            reverse('civic:article_manage'),
            reverse('civic:dictionary_manage'),
            reverse('civic:claim_manage'),
        ]:
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertRedirects(res, reverse('accounts:citizen_dashboard'))

    # 3. F-05 & BR-10/BR-13: unique URL and linked source cannot be deleted
    def test_source_uniqueness_and_protected_delete(self):
        self.client.force_login(self.editor_a)
        dup_res = self.client.post(
            reverse('civic:source_add'),
            {'title': 'Duplicate URL', 'url': self.source_1.url},
        )
        self.assertEqual(dup_res.status_code, 200)
        self.assertContains(dup_res, 'already recorded')

        # Linked source cannot be deleted (BR-13)
        del_linked = self.client.post(reverse('civic:source_delete', args=[self.source_1.pk]))
        self.assertRedirects(del_linked, reverse('civic:source_list'))
        self.assertTrue(Source.objects.filter(pk=self.source_1.pk).exists())

        # Unlinked source deletes cleanly
        unlinked = Source.objects.create(
            title='Temporary Source',
            url='https://example.org/temp',
            created_by=self.editor_a,
        )
        del_ok = self.client.post(reverse('civic:source_delete', args=[unlinked.pk]))
        self.assertRedirects(del_ok, reverse('civic:source_list'))
        self.assertFalse(Source.objects.filter(pk=unlinked.pk).exists())

    # 4. F-02 & BR-11/BR-18/BR-26: politician publish rule, visibility, and view count
    def test_politician_publish_requires_source_and_tracks_views(self):
        self.client.force_login(self.editor_a)
        payload = {
            'first_name': 'Grace',
            'last_name': 'Poe',
            'party': '',
            'new_party': '',
            'birth_date': '1968-09-03',
            'biography': 'Philippine Senator advocating freedom of information and child welfare.',
            'status': Politician.Status.PUBLISHED,
            'terms-TOTAL_FORMS': '1',
            'terms-INITIAL_FORMS': '0',
            'terms-MIN_NUM_FORMS': '0',
            'terms-MAX_NUM_FORMS': '1000',
            'terms-0-position': str(self.pos_senator.pk),
            'terms-0-start_year': '2019',
            'terms-0-end_year': '2025',
        }
        res = self.client.post(reverse('politicians:add'), payload)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'At least one verified source must be linked')

        # Citizen viewing published politician increments view_count
        self.client.force_login(self.citizen)
        before = self.politician.view_count
        detail_res = self.client.get(reverse('politicians:detail', args=[self.politician.pk]))
        self.assertEqual(detail_res.status_code, 200)
        self.politician.refresh_from_db()
        self.assertEqual(self.politician.view_count, before + 1)

        # Draft politician hidden from Citizen (BR-18)
        draft_pol = Politician.objects.create(
            first_name='Draft',
            last_name='Official',
            birth_date=date(1970, 1, 1),
            biography='Draft profile not yet verified with external source citations.',
            status=Politician.Status.DRAFT,
            created_by=self.editor_a,
        )
        self.assertEqual(
            self.client.get(reverse('politicians:detail', args=[draft_pol.pk])).status_code,
            404,
        )

    # 5. F-03 & F-06 & BR-11/BR-18: News CRUD, source requirement, search, ownership
    def test_article_lifecycle_search_and_ownership(self):
        self.client.force_login(self.editor_a)

        # Reject publishing without source (BR-11)
        bad_res = self.client.post(
            reverse('civic:article_add'),
            {
                'title': 'Senate Approves Education Measure',
                'summary': 'The Senate approved a landmark public education bill on third reading.',
                'status': ContentStatus.PUBLISHED,
            },
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertContains(bad_res, 'cannot be published unless at least one source is linked')

        # Publish with source succeeds
        ok_res = self.client.post(
            reverse('civic:article_add'),
            {
                'title': 'Senate Approves Education Measure',
                'summary': 'The Senate approved a landmark public education bill on third reading.',
                'status': ContentStatus.PUBLISHED,
                'sources': [str(self.source_1.pk)],
            },
        )
        self.assertRedirects(ok_res, reverse('civic:article_manage'))
        article = Article.objects.get(title='Senate Approves Education Measure')

        # Draft article stays hidden from citizens
        draft_art = Article.objects.create(
            title='Internal Draft Briefing',
            summary='Unpublished editorial draft awaiting source verification.',
            status=ContentStatus.DRAFT,
            created_by=self.editor_a,
        )

        self.client.force_login(self.citizen)
        search_res = self.client.get(reverse('civic:article_list'), {'q': 'Education'})
        self.assertEqual(search_res.status_code, 200)
        self.assertContains(search_res, 'Senate Approves Education Measure')
        self.assertNotContains(search_res, 'Internal Draft Briefing')
        self.assertEqual(
            self.client.get(reverse('civic:article_detail', args=[draft_art.pk])).status_code,
            404,
        )

        # Editor B blocked from modifying Editor A's article
        self.client.force_login(self.editor_b)
        self.assertEqual(
            self.client.get(reverse('civic:article_edit', args=[article.pk])).status_code,
            403,
        )

    # 6. F-04 & F-06 & BR-19/BR-26: Civic dictionary uniqueness, search, views, and 50-term seed
    def test_dictionary_uniqueness_search_views_and_seed(self):
        self.client.force_login(self.editor_a)
        create_res = self.client.post(
            reverse('civic:dictionary_add'),
            {
                'term': 'Quorum',
                'definition': 'The minimum number of lawmakers required to validly conduct session business.',
                'status': ContentStatus.PUBLISHED,
            },
        )
        self.assertRedirects(create_res, reverse('civic:dictionary_manage'))

        # Case-insensitive duplicate rejected (BR-19)
        dup_res = self.client.post(
            reverse('civic:dictionary_add'),
            {
                'term': 'quorum',
                'definition': 'Duplicate definition that must be rejected by case-insensitive uniqueness.',
                'status': ContentStatus.DRAFT,
            },
        )
        self.assertEqual(dup_res.status_code, 200)
        self.assertContains(dup_res, 'already exists')

        term = DictionaryTerm.objects.get(term='Quorum')
        self.client.force_login(self.citizen)
        list_res = self.client.get(reverse('civic:dictionary_list'), {'q': 'lawmakers'})
        self.assertContains(list_res, 'Quorum')

        detail_res = self.client.get(reverse('civic:dictionary_detail', args=[term.pk]))
        self.assertEqual(detail_res.status_code, 200)
        term.refresh_from_db()
        self.assertEqual(term.view_count, 1)

        # Seed command populates 50 dictionary terms + sources + news + sample claims
        call_command('load_civic_data')
        self.assertGreaterEqual(DictionaryTerm.objects.count(), 50)
        self.assertGreaterEqual(Article.objects.count(), 3)
        self.assertGreaterEqual(Claim.objects.count(), 1)

    # 7. F-07 & BR-11/BR-12/BR-15/BR-16: Claim comparison with SUPPORTS/CONFLICTS and no verdict
    def test_claim_comparison_rules_and_no_verdict(self):
        # Verify BR-16 at schema level: Claim model intentionally has no verdict field
        field_names = {f.name for f in Claim._meta.get_fields()}
        self.assertNotIn('verdict', field_names)

        self.client.force_login(self.editor_a)
        # Reject publishing claim without sources
        bad_payload = {
            'politician': str(self.politician.pk),
            'claim_text': 'Healthcare allocations increased substantially in the national budget.',
            'status': ContentStatus.PUBLISHED,
            'sources-TOTAL_FORMS': '1',
            'sources-INITIAL_FORMS': '0',
            'sources-MIN_NUM_FORMS': '0',
            'sources-MAX_NUM_FORMS': '1000',
            'sources-0-source': '',
            'sources-0-relationship': '',
        }
        bad_res = self.client.post(reverse('civic:claim_add'), bad_payload)
        self.assertEqual(bad_res.status_code, 200)
        self.assertContains(bad_res, 'At least one supporting or conflicting source')

        # Valid claim with supporting + conflicting sources
        ok_payload = {
            'politician': str(self.politician.pk),
            'claim_text': 'Healthcare allocations increased substantially in the national budget.',
            'status': ContentStatus.PUBLISHED,
            'sources-TOTAL_FORMS': '2',
            'sources-INITIAL_FORMS': '0',
            'sources-MIN_NUM_FORMS': '0',
            'sources-MAX_NUM_FORMS': '1000',
            'sources-0-source': str(self.source_1.pk),
            'sources-0-relationship': ClaimSource.Relationship.SUPPORTS,
            'sources-1-source': str(self.source_2.pk),
            'sources-1-relationship': ClaimSource.Relationship.CONFLICTS,
        }
        ok_res = self.client.post(reverse('civic:claim_add'), ok_payload)
        self.assertRedirects(ok_res, reverse('civic:claim_manage'))

        claim = Claim.objects.get(politician=self.politician)
        self.client.force_login(self.citizen)
        detail_res = self.client.get(reverse('civic:claim_detail', args=[claim.pk]))
        self.assertEqual(detail_res.status_code, 200)
        self.assertContains(detail_res, 'Supporting sources (1)')
        self.assertContains(detail_res, 'Conflicting sources (1)')
        self.assertContains(detail_res, 'without issuing a true or false verdict')

    # 8. F-10: Admin summary reports display content counts, breakdowns, and top viewed
    def test_admin_dashboard_summary_reports(self):
        Article.objects.create(
            title='Public Audit Release',
            summary='COA published annual audit summaries for national departments.',
            status=ContentStatus.PUBLISHED,
            created_by=self.editor_a,
        )
        DictionaryTerm.objects.create(
            term='Veto',
            definition='The constitutional power of the President to reject an enrolled bill.',
            status=ContentStatus.PUBLISHED,
            view_count=12,
            created_by=self.editor_a,
        )

        self.client.force_login(self.admin)
        res = self.client.get(reverse('accounts:admin_dashboard'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'Records per category')
        self.assertContains(res, 'Officials per position')
        self.assertContains(res, 'Officials per party')
        self.assertContains(res, 'Most viewed profiles')
        self.assertContains(res, 'Most viewed dictionary terms')
        self.assertContains(res, 'Veto')
        self.assertContains(res, 'Correction review queue')

    # 9. F-09 & BR-20/BR-21: Bookmarks toggle, list, single-target & uniqueness constraints
    def test_bookmarks_toggle_and_constraints(self):
        article = Article.objects.create(
            title='Bookmarkable Governance Update',
            summary='Published news summary verified with official sources for citizen bookmarking.',
            status=ContentStatus.PUBLISHED,
            created_by=self.editor_a,
        )
        term = DictionaryTerm.objects.create(
            term='Plenary Session',
            definition='A formal sitting of the entire membership of the Senate or House.',
            status=ContentStatus.PUBLISHED,
            created_by=self.editor_a,
        )
        draft_article = Article.objects.create(
            title='Hidden Draft Entry',
            summary='Unpublished draft entry that citizens must not be able to bookmark.',
            status=ContentStatus.DRAFT,
            created_by=self.editor_a,
        )

        self.client.force_login(self.citizen)
        # Bookmark politician, article, and term
        self.assertEqual(
            self.client.post(reverse('civic:bookmark_toggle', args=['politician', self.politician.pk])).status_code,
            302,
        )
        self.assertEqual(
            self.client.post(reverse('civic:bookmark_toggle', args=['article', article.pk])).status_code,
            302,
        )
        self.assertEqual(
            self.client.post(reverse('civic:bookmark_toggle', args=['term', term.pk])).status_code,
            302,
        )
        self.assertEqual(Bookmark.objects.filter(user=self.citizen).count(), 3)

        bm_res = self.client.get(reverse('civic:bookmark_list'))
        self.assertEqual(bm_res.status_code, 200)
        self.assertContains(bm_res, self.politician.full_name)
        self.assertContains(bm_res, 'Bookmarkable Governance Update')
        self.assertContains(bm_res, 'Plenary Session')

        # Citizens cannot bookmark DRAFT items (BR-18)
        self.assertEqual(
            self.client.post(reverse('civic:bookmark_toggle', args=['article', draft_article.pk])).status_code,
            404,
        )

        # DB constraint checks (BR-20 single target, BR-21 uniqueness)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Bookmark.objects.create(user=self.citizen, politician=self.politician, article=article)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Bookmark.objects.create(user=self.citizen, politician=self.politician)

        # Toggling again removes bookmark
        self.client.post(reverse('civic:bookmark_toggle', args=['politician', self.politician.pk]))
        self.assertEqual(Bookmark.objects.filter(user=self.citizen).count(), 2)

    # 10. F-08 & BR-22/BR-23/BR-24/BR-25: Editor submits correction, Admin approves/rejects
    def test_correction_submission_and_admin_review_workflow(self):
        # Citizen and Admin cannot submit corrections (BR-23: Editors only)
        self.client.force_login(self.citizen)
        self.assertRedirects(
            self.client.get(reverse('civic:correction_submit')),
            reverse('accounts:citizen_dashboard'),
        )
        self.client.force_login(self.admin)
        self.assertRedirects(
            self.client.get(reverse('civic:correction_submit')),
            reverse('accounts:admin_dashboard'),
        )

        # Editor submitting with 0 targets rejected (BR-22)
        self.client.force_login(self.editor_a)
        bad_res = self.client.post(
            reverse('civic:correction_submit'),
            {'description': 'Please update the biography wording to cite the 2025 Senate record.'},
        )
        self.assertEqual(bad_res.status_code, 200)
        self.assertContains(bad_res, 'must target exactly one record')

        # Valid submission creates PENDING correction without reviewer (BR-25)
        ok_res = self.client.post(
            reverse('civic:correction_submit'),
            {
                'politician': str(self.politician.pk),
                'description': 'Please update the biography wording to cite the 2025 Senate record.',
            },
        )
        self.assertRedirects(ok_res, reverse('civic:correction_list'))
        corr = Correction.objects.get(politician=self.politician)
        self.assertEqual(corr.status, Correction.ReviewStatus.PENDING)
        self.assertEqual(corr.submitted_by, self.editor_a)
        self.assertIsNone(corr.reviewed_by)
        self.assertIsNone(corr.reviewed_at)

        # Editor cannot approve/reject corrections (BR-24)
        self.assertRedirects(
            self.client.post(
                reverse('civic:correction_review', args=[corr.pk]),
                {'decision': Correction.ReviewStatus.APPROVED},
            ),
            reverse('accounts:editor_dashboard'),
        )

        # Admin approves correction -> reviewed_by & reviewed_at populated (BR-24, BR-25)
        self.client.force_login(self.admin)
        rev_res = self.client.post(
            reverse('civic:correction_review', args=[corr.pk]),
            {'decision': Correction.ReviewStatus.APPROVED},
        )
        self.assertRedirects(rev_res, reverse('civic:correction_list'))
        corr.refresh_from_db()
        self.assertEqual(corr.status, Correction.ReviewStatus.APPROVED)
        self.assertEqual(corr.reviewed_by, self.admin)
        self.assertIsNotNone(corr.reviewed_at)

        # DB review consistency check (BR-25)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Correction.objects.create(
                    politician=self.politician,
                    submitted_by=self.editor_a,
                    description='Invalid reviewed row without reviewer metadata.',
                    status=Correction.ReviewStatus.REJECTED,
                )
