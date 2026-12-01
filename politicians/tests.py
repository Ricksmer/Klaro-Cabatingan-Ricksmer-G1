from datetime import date, timedelta
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from accounts.models import User

from .models import Party, Politician, Position, TermOfOffice


class PoliticianCoreFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.pos_president, _ = Position.objects.get_or_create(name='President', defaults={'rank': 1})
        cls.pos_vp, _ = Position.objects.get_or_create(name='Vice President', defaults={'rank': 2})
        cls.pos_senator, _ = Position.objects.get_or_create(name='Senator', defaults={'rank': 3})

        cls.party_np = Party.objects.create(name='Nacionalista Party', abbreviation='NP')

        cls.admin = User.objects.create_user(
            username='admin_user',
            email='admin_test@klaro.ph',
            password='StrongPassword123!',
            first_name='Admin',
            last_name='User',
            role=User.Role.ADMIN,
        )
        cls.editor_a = User.objects.create_user(
            username='editor_a',
            email='editor_a@klaro.ph',
            password='StrongPassword123!',
            first_name='Elena',
            last_name='Santos',
            role=User.Role.EDITOR,
        )
        cls.editor_b = User.objects.create_user(
            username='editor_b',
            email='editor_b@klaro.ph',
            password='StrongPassword123!',
            first_name='Marco',
            last_name='Reyes',
            role=User.Role.EDITOR,
        )
        cls.citizen = User.objects.create_user(
            username='citizen_user',
            email='citizen_test@klaro.ph',
            password='StrongPassword123!',
            first_name='Juan',
            last_name='Dela Cruz',
            role=User.Role.CITIZEN,
        )

        cls.politician_a = Politician.objects.create(
            first_name='Risa',
            last_name='Hontiveros',
            party=None,
            birth_date=date(1966, 2, 24),
            biography='Two-term Philippine Senator known for authoring mental health and social welfare legislation.',
            created_by=cls.editor_a,
        )
        cls.term_a = TermOfOffice.objects.create(
            politician=cls.politician_a,
            position=cls.pos_senator,
            start_year=2022,
            end_year=2028,
        )

    def _valid_post_payload(self, **overrides):
        data = {
            'first_name': 'Bam',
            'last_name': 'Aquino',
            'party': '',
            'new_party': 'Katipunan ng Nagkakaisang Pilipino',
            'birth_date': '1977-05-07',
            'biography': 'Philippine Senator who authored the Universal Access to Quality Tertiary Education Act.',
            'terms-TOTAL_FORMS': '1',
            'terms-INITIAL_FORMS': '0',
            'terms-MIN_NUM_FORMS': '0',
            'terms-MAX_NUM_FORMS': '1000',
            'terms-0-position': str(self.pos_senator.pk),
            'terms-0-start_year': '2025',
            'terms-0-end_year': '2031',
        }
        data.update(overrides)
        return data

    # 1. Valid input: create politician + term + new party
    def test_create_politician_valid(self):
        self.client.force_login(self.editor_a)
        response = self.client.post(reverse('politicians:add'), self._valid_post_payload())
        self.assertRedirects(response, reverse('politicians:manage'))

        created = Politician.objects.get(first_name='Bam', last_name='Aquino')
        self.assertEqual(created.created_by, self.editor_a)
        self.assertEqual(created.party.name, 'Katipunan ng Nagkakaisang Pilipino')
        self.assertEqual(created.terms.count(), 1)
        self.assertEqual(created.current_term.start_year, 2025)

    # 2. Valid input: edit own politician and save multiple terms (ISS-02)
    def test_edit_own_politician_and_multiple_terms_valid(self):
        self.client.force_login(self.editor_a)
        payload = {
            'first_name': 'Risa',
            'last_name': 'Hontiveros',
            'party': str(self.party_np.pk),
            'new_party': '',
            'birth_date': '1966-02-24',
            'biography': 'Updated biography covering two consecutive terms in the Senate of the Philippines.',
            'terms-TOTAL_FORMS': '2',
            'terms-INITIAL_FORMS': '1',
            'terms-MIN_NUM_FORMS': '0',
            'terms-MAX_NUM_FORMS': '1000',
            'terms-0-id': str(self.term_a.pk),
            'terms-0-position': str(self.pos_senator.pk),
            'terms-0-start_year': '2022',
            'terms-0-end_year': '2028',
            'terms-1-position': str(self.pos_senator.pk),
            'terms-1-start_year': '2016',
            'terms-1-end_year': '2022',
        }
        response = self.client.post(reverse('politicians:edit', args=[self.politician_a.pk]), payload)
        self.assertRedirects(response, reverse('politicians:manage'))
        self.politician_a.refresh_from_db()
        self.assertEqual(self.politician_a.terms.count(), 2)

    # 3. Delete confirmation + POST-only deletion
    def test_delete_own_politician_requires_post(self):
        self.client.force_login(self.editor_a)
        delete_url = reverse('politicians:delete', args=[self.politician_a.pk])

        get_res = self.client.get(delete_url)
        self.assertEqual(get_res.status_code, 200)
        self.assertTrue(Politician.objects.filter(pk=self.politician_a.pk).exists())

        post_res = self.client.post(delete_url)
        self.assertRedirects(post_res, reverse('politicians:manage'))
        self.assertFalse(Politician.objects.filter(pk=self.politician_a.pk).exists())

    # 4. Invalid input: future birth date rejected
    def test_create_politician_future_birth_date_rejected(self):
        self.client.force_login(self.editor_a)
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        response = self.client.post(
            reverse('politicians:add'),
            self._valid_post_payload(birth_date=tomorrow),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Birth date must be in the past.')
        self.assertFalse(Politician.objects.filter(first_name='Bam', last_name='Aquino').exists())

    # 5. Business rule: constitutional minimum age enforced
    def test_create_politician_underage_for_office_rejected(self):
        self.client.force_login(self.editor_a)
        response = self.client.post(
            reverse('politicians:add'),
            self._valid_post_payload(birth_date='2000-05-07'),  # 25 in 2025 (< 35 for Senator)
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'must be at least 35 years old')
        self.assertFalse(Politician.objects.filter(first_name='Bam', last_name='Aquino').exists())

    # 6. Business rule: term > 6 years or end < start rejected
    def test_create_politician_invalid_term_years_rejected(self):
        self.client.force_login(self.editor_a)
        response = self.client.post(
            reverse('politicians:add'),
            self._valid_post_payload(**{'terms-0-start_year': '2022', 'terms-0-end_year': '2030'}),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'A term cannot be longer than 6 years.')
        self.assertFalse(Politician.objects.filter(first_name='Bam', last_name='Aquino').exists())

    # 7. Business rule: no overlapping single-holder President term
    def test_create_politician_overlapping_president_term_rejected(self):
        pres = Politician.objects.create(
            first_name='Ferdinand',
            last_name='Marcos Jr.',
            birth_date=date(1957, 9, 13),
            biography='Serving as the 17th President of the Republic of the Philippines since 2022.',
            created_by=self.editor_a,
        )
        TermOfOffice.objects.create(
            politician=pres,
            position=self.pos_president,
            start_year=2022,
            end_year=2028,
        )

        self.client.force_login(self.editor_a)
        response = self.client.post(
            reverse('politicians:add'),
            self._valid_post_payload(
                birth_date='1965-05-07',
                **{
                    'terms-0-position': str(self.pos_president.pk),
                    'terms-0-start_year': '2022',
                    'terms-0-end_year': '2028',
                },
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'already recorded as President')

    # 8. Invalid input: duplicate politician identity rejected
    def test_create_duplicate_politician_rejected(self):
        self.client.force_login(self.editor_a)
        response = self.client.post(
            reverse('politicians:add'),
            self._valid_post_payload(
                first_name='risa',
                last_name='HONTIVEROS',
                birth_date='1966-02-24',
            ),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'A politician with this name and birth date already exists.')

    # 9. Invalid input: oversized upload (> 2 MB) rejected
    def test_create_politician_oversized_photo_rejected(self):
        self.client.force_login(self.editor_a)
        buf = BytesIO()
        Image.new('RGB', (16, 16), color=(16, 35, 63)).save(buf, format='JPEG')
        valid_jpeg_header = buf.getvalue()
        big_file = SimpleUploadedFile(
            'huge.jpg',
            valid_jpeg_header + (b'\x00' * (2 * 1024 * 1024 + 512)),
            content_type='image/jpeg',
        )
        response = self.client.post(
            reverse('politicians:add'),
            self._valid_post_payload(photo=big_file),
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Photo must be 2 MB or smaller.')

    # 10. Security: anonymous user is redirected to login on EVERY core view
    def test_all_core_views_require_login(self):
        urls = [
            reverse('politicians:directory'),
            reverse('politicians:detail', args=[self.politician_a.pk]),
            reverse('politicians:manage'),
            reverse('politicians:add'),
            reverse('politicians:edit', args=[self.politician_a.pk]),
            reverse('politicians:delete', args=[self.politician_a.pk]),
            reverse('politicians:party_list'),
        ]
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse('accounts:login'), response.url)

    # 11. Security: Citizen role is blocked from management views
    def test_citizen_blocked_from_editor_views(self):
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse('politicians:directory')).status_code, 200)

        for url in [
            reverse('politicians:manage'),
            reverse('politicians:add'),
            reverse('politicians:edit', args=[self.politician_a.pk]),
            reverse('politicians:delete', args=[self.politician_a.pk]),
        ]:
            with self.subTest(url=url):
                res = self.client.get(url)
                self.assertRedirects(res, reverse('accounts:citizen_dashboard'))

        post_del = self.client.post(reverse('politicians:delete', args=[self.politician_a.pk]))
        self.assertRedirects(post_del, reverse('accounts:citizen_dashboard'))
        self.assertTrue(Politician.objects.filter(pk=self.politician_a.pk).exists())

    # 12. Blocked access to another user's record: Editor B cannot edit Editor A's politician
    def test_editor_cannot_edit_other_editors_politician(self):
        self.client.force_login(self.editor_b)
        edit_url = reverse('politicians:edit', args=[self.politician_a.pk])

        get_res = self.client.get(edit_url)
        self.assertEqual(get_res.status_code, 403)
        self.assertTemplateUsed(get_res, '403.html')

        post_res = self.client.post(
            edit_url,
            self._valid_post_payload(
                first_name='Tampered',
                last_name='Name',
                birth_date='1966-02-24',
            ),
        )
        self.assertEqual(post_res.status_code, 403)
        self.politician_a.refresh_from_db()
        self.assertEqual(self.politician_a.first_name, 'Risa')

    # 13. Blocked access to another user's record: Editor B cannot delete Editor A's politician
    def test_editor_cannot_delete_other_editors_politician(self):
        self.client.force_login(self.editor_b)
        delete_url = reverse('politicians:delete', args=[self.politician_a.pk])

        self.assertEqual(self.client.get(delete_url).status_code, 403)
        self.assertEqual(self.client.post(delete_url).status_code, 403)
        self.assertTrue(Politician.objects.filter(pk=self.politician_a.pk).exists())

    # 14. Admin oversight: Admin can edit and delete any politician
    def test_admin_can_edit_and_delete_any_politician(self):
        self.client.force_login(self.admin)
        get_res = self.client.get(reverse('politicians:edit', args=[self.politician_a.pk]))
        self.assertEqual(get_res.status_code, 200)

        del_res = self.client.post(reverse('politicians:delete', args=[self.politician_a.pk]))
        self.assertRedirects(del_res, reverse('politicians:manage'))
        self.assertFalse(Politician.objects.filter(pk=self.politician_a.pk).exists())

    # 15. Error handling & seeding: invalid ID returns custom 404, load_politicians populates verified data
    def test_nonexistent_politician_returns_custom_404_and_seed_command(self):
        self.client.force_login(self.citizen)
        res = self.client.get(reverse('politicians:detail', args=[999999]))
        self.assertEqual(res.status_code, 404)
        self.assertTemplateUsed(res, '404.html')

        call_command('load_politicians')
        self.assertGreaterEqual(Politician.objects.count(), 26)

    # 16. Party management (ISS-04) & SET_NULL integrity
    def test_party_rename_and_delete_sets_independent(self):
        self.politician_a.party = self.party_np
        self.politician_a.save()

        self.client.force_login(self.editor_a)
        edit_res = self.client.post(
            reverse('politicians:party_edit', args=[self.party_np.pk]),
            {'name': 'Nacionalista Party Updated', 'abbreviation': 'NP'},
        )
        self.assertRedirects(edit_res, reverse('politicians:party_list'))
        self.party_np.refresh_from_db()
        self.assertEqual(self.party_np.name, 'Nacionalista Party Updated')

        del_res = self.client.post(reverse('politicians:party_delete', args=[self.party_np.pk]))
        self.assertRedirects(del_res, reverse('politicians:party_list'))
        self.politician_a.refresh_from_db()
        self.assertIsNone(self.politician_a.party)
