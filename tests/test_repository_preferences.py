from unittest import TestCase

from launchpad_desktop.repository_preferences import (
    association_key, forget_association, read_association, save_association,
)

LINK = "https://api.launchpad.net/devel/~owner/project/+git/source"
IDENTITY = ("lp-user", "gh-user", "gh-user/private-repo")


class Settings:
    def __init__(self):
        self.data = {}

    def value(self, key, default, type=str):
        return self.data.get(key, default)

    def setValue(self, key, value):
        self.data[key] = value

    def remove(self, key):
        self.data.pop(key, None)


class RepositoryPreferenceTests(TestCase):
    def test_roundtrip_case_insensitive_and_no_plain_private_name(self):
        settings = Settings()
        save_association(settings, IDENTITY, LINK)
        self.assertEqual(read_association(settings, tuple(v.upper() for v in IDENTITY)), LINK)
        self.assertNotIn("private-repo", str(settings.data))
        self.assertNotIn("gh-user", str(settings.data))

    def test_account_and_repository_isolation(self):
        settings = Settings()
        save_association(settings, IDENTITY, LINK)
        for identity in (("other", *IDENTITY[1:]), (IDENTITY[0], "other", IDENTITY[2]), (*IDENTITY[:2], "gh-user/other")):
            self.assertEqual(read_association(settings, identity), "")

    def test_replace_and_forget(self):
        settings = Settings()
        save_association(settings, IDENTITY, LINK)
        second = LINK + "-other"
        save_association(settings, IDENTITY, second)
        self.assertEqual(read_association(settings, IDENTITY), second)
        forget_association(settings, IDENTITY)
        self.assertEqual(read_association(settings, IDENTITY), "")

    def test_invalid_or_secret_urls_are_not_saved(self):
        settings = Settings()
        for url in ("", LINK + "?token=secret", LINK + "#fragment", LINK.replace("https", "http"),
                    "https://user:token@api.launchpad.net/devel/~owner/+git/repo", "https://github.com/owner/repo"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                save_association(settings, IDENTITY, url)
        self.assertEqual(settings.data, {})
        settings.data[association_key(*IDENTITY)] = "https://github.com/owner/repo"
        self.assertEqual(read_association(settings, IDENTITY), "")

    def test_empty_identity_rejected(self):
        with self.assertRaises(ValueError):
            association_key("", *IDENTITY[1:])
