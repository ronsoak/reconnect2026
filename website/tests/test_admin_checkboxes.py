from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone


class AdminCheckboxTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = get_user_model().objects.create_superuser(
            username="admin", password="test-password",
        )
        cls.user = get_user_model().objects.create_user(username="editor", password="test-password")
        cls.group = Group.objects.create(name="Editors")
        cls.permission = Permission.objects.get(content_type__app_label="website", codename="change_sites")
        cls.other_permission = Permission.objects.get(content_type__app_label="website", codename="view_sites")
        cls.group.permissions.add(cls.permission)
        cls.user.groups.add(cls.group)
        cls.user.user_permissions.add(cls.permission)

    def setUp(self):
        self.client.force_login(self.admin)

    def test_group_permissions_are_checkboxes_and_save(self):
        url = reverse("admin:auth_group_change", args=[self.group.pk])
        response = self.client.get(url)
        self.assertContains(response, 'type="checkbox" name="permissions"')
        self.assertNotContains(response, "Hold down")
        form = response.context["adminform"].form
        self.assertEqual(list(form["permissions"].value()), [self.permission.pk])
        response = self.client.post(url, {
            "name": self.group.name, "permissions": [self.other_permission.pk], "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        self.assertQuerySetEqual(self.group.permissions.all(), [self.other_permission])

    def test_user_group_and_permissions_are_checkboxes_and_save(self):
        url = reverse("admin:auth_user_change", args=[self.user.pk])
        response = self.client.get(url)
        self.assertContains(response, 'type="checkbox" name="groups"')
        self.assertContains(response, 'type="checkbox" name="user_permissions"')
        self.assertNotContains(response, "Hold down")
        form = response.context["adminform"].form
        self.assertEqual(list(form["groups"].value()), [self.group.pk])
        self.assertEqual(list(form["user_permissions"].value()), [self.permission.pk])
        joined = timezone.localtime(self.user.date_joined)
        response = self.client.post(url, {
            "username": self.user.username,
            "is_active": "on",
            "date_joined_0": joined.strftime("%Y-%m-%d"),
            "date_joined_1": joined.strftime("%H:%M:%S"),
            "groups": [self.group.pk],
            "user_permissions": [self.other_permission.pk],
            "_save": "Save",
        })
        self.assertEqual(response.status_code, 302)
        self.assertQuerySetEqual(self.user.groups.all(), [self.group])
        self.assertQuerySetEqual(self.user.user_permissions.all(), [self.other_permission])
