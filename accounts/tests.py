from django.test import TestCase
from django.urls import reverse

from .models import User


class AccountStandardFeatureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            username='admin_std',
            email='admin_std@klaro.ph',
            password='StrongPassword123!',
            first_name='Admin',
            last_name='Account',
            role=User.Role.ADMIN,
        )
        cls.editor = User.objects.create_user(
            username='editor_std',
            email='editor_std@klaro.ph',
            password='StrongPassword123!',
            first_name='Editor',
            last_name='Account',
            role=User.Role.EDITOR,
        )
        cls.citizen = User.objects.create_user(
            username='citizen_std',
            email='citizen_std@klaro.ph',
            password='StrongPassword123!',
            first_name='Citizen',
            last_name='Account',
            role=User.Role.CITIZEN,
        )

    def test_account_registration_creates_citizen_with_hashed_password(self):
        response = self.client.post(reverse('accounts:register'), {
            'first_name': 'Maria',
            'last_name': 'Clara',
            'username': 'mariaclara',
            'email': 'maria@klaro.ph',
            'contact_number': '09171234567',
            'password1': 'CivicPass2026!',
            'password2': 'CivicPass2026!',
        })
        self.assertRedirects(response, reverse('accounts:login'))
        user = User.objects.get(username='mariaclara')
        self.assertEqual(user.role, User.Role.CITIZEN)
        self.assertNotEqual(user.password, 'CivicPass2026!')
        self.assertTrue(user.check_password('CivicPass2026!'))

    def test_email_login_and_post_only_logout(self):
        login_res = self.client.post(reverse('accounts:login'), {
            'email': 'editor_std@klaro.ph',
            'password': 'StrongPassword123!',
        })
        self.assertRedirects(login_res, reverse('accounts:editor_dashboard'))

        get_logout = self.client.get(reverse('accounts:logout'))
        self.assertEqual(get_logout.status_code, 405)

        post_logout = self.client.post(reverse('accounts:logout'))
        self.assertRedirects(post_logout, reverse('accounts:login'))

    def test_role_based_dashboard_isolation(self):
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse('accounts:citizen_dashboard')).status_code, 200)
        self.assertRedirects(
            self.client.get(reverse('accounts:admin_dashboard')),
            reverse('accounts:citizen_dashboard'),
        )
        self.assertRedirects(
            self.client.get(reverse('accounts:editor_dashboard')),
            reverse('accounts:citizen_dashboard'),
        )

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('accounts:admin_dashboard')).status_code, 200)

    def test_profile_view_and_edit_own_account(self):
        self.client.force_login(self.citizen)
        self.assertEqual(self.client.get(reverse('accounts:profile')).status_code, 200)

        edit_res = self.client.post(reverse('accounts:profile_edit'), {
            'first_name': 'Updated',
            'last_name': 'Citizen',
            'email': 'citizen_std@klaro.ph',
            'contact_number': '+63 917 555 0199',
        })
        self.assertRedirects(edit_res, reverse('accounts:profile'))
        self.citizen.refresh_from_db()
        self.assertEqual(self.citizen.first_name, 'Updated')

    def test_missing_local_profile_photo_falls_back_cleanly(self):
        self.citizen.profile_photo = 'profile_photos/does_not_exist_on_disk.jpg'
        self.citizen.save()
        self.assertFalse(self.citizen.has_profile_photo)
        self.client.force_login(self.citizen)
        res = self.client.get(reverse('accounts:profile'))
        self.assertEqual(res.status_code, 200)
