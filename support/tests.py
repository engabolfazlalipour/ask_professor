from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from support.models import SupportChat, SupportConfig, SupportMessage


class SupportFlow(TestCase):
    @classmethod
    def setUpTestData(cls):
        mk = lambda u, role='student', **kw: User.objects.create_user(u, password='pw12345!x', first_name=u, role=role, **kw)
        cls.stu, cls.stu2 = mk('stu1'), mk('stu2')
        cls.prof = mk('prof1', 'professor')
        cls.pend = mk('pend', 'professor', is_approved=False)
        cls.a1 = mk('adm1', is_staff=True)
        cls.a2 = mk('adm2', is_staff=True)
        cls.cfg = SupportConfig.load()
        cls.cfg.agents.add(cls.a1, cls.a2)

    def login(self, user):
        c = self.client_class()
        assert c.login(username=user.username, password='pw12345!x')
        return c

    def test_anonymous_redirected_footer_visible(self):
        r = self.client.get(reverse('support_chat'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/login', r['Location'])
        self.assertContains(self.client.get(reverse('login')), 'ارتباط با پشتیبانی')

    def test_user_creates_chat_and_sends(self):
        c = self.login(self.stu)
        self.assertEqual(c.get(reverse('support_chat')).status_code, 200)
        self.assertTrue(SupportChat.objects.filter(user=self.stu).exists())
        r = c.post(reverse('support_chat'), {'body': 'سلام، مشکل دارم'})
        self.assertRedirects(r, reverse('support_chat'))
        m = SupportMessage.objects.get()
        self.assertFalse(m.from_support)
        self.assertContains(c.get(reverse('support_chat')), 'سلام، مشکل دارم')

    def test_agent_sees_and_replies_user_gets_unread(self):
        u = self.login(self.stu)
        u.post(reverse('support_chat'), {'body': 'کمک'})
        chat = SupportChat.objects.get(user=self.stu)
        a = self.login(self.a1)
        r = a.get(reverse('support_agent_inbox'))
        self.assertEqual(len(r.context['chats']), 1)
        self.assertEqual(r.context['chats'][0].unread, 1)
        a.post(reverse('support_agent_chat', args=[chat.pk]), {'body': 'در خدمتیم'})
        self.assertTrue(SupportMessage.objects.filter(from_support=True).exists())
        # آیکن نخوانده برای کاربر در فوتر
        r = u.get(reverse('inbox'))
        self.assertEqual(r.context['support_unread'], 1)
        u.get(reverse('support_chat'))
        self.assertEqual(u.get(reverse('inbox')).context['support_unread'], 0)

    def test_poll(self):
        u = self.login(self.stu)
        u.post(reverse('support_chat'), {'body': 'یک'})
        chat = SupportChat.objects.get(user=self.stu)
        self.login(self.a1).post(reverse('support_agent_chat', args=[chat.pk]), {'body': 'پاسخ'})
        d = u.get(reverse('support_poll') + '?after=0').json()
        self.assertIn('پاسخ', d['html'])
        self.assertEqual(u.get(reverse('support_poll') + f'?after={d["last_id"]}').json()['html'], '')

    def test_non_agent_cannot_use_agent_pages(self):
        u = self.login(self.stu)
        u.post(reverse('support_chat'), {'body': 'x'})
        chat = SupportChat.objects.get(user=self.stu)
        other = self.login(self.stu2)
        for url in (reverse('support_agent_inbox'), reverse('support_agent_chat', args=[chat.pk]),
                    reverse('support_agent_poll', args=[chat.pk])):
            self.assertEqual(other.get(url).status_code, 403)

    def test_users_cannot_see_each_others_chat(self):
        self.login(self.stu).post(reverse('support_chat'), {'body': 'راز من'})
        r = self.login(self.stu2).get(reverse('support_chat'))
        self.assertNotContains(r, 'راز من')

    def test_assigned_chat_hidden_from_other_agents(self):
        self.login(self.stu).post(reverse('support_chat'), {'body': 'x'})
        chat = SupportChat.objects.get(user=self.stu)
        chat.agent = self.a1
        chat.save()
        self.assertEqual(len(self.login(self.a1).get(reverse('support_agent_inbox')).context['chats']), 1)
        a2 = self.login(self.a2)
        self.assertEqual(len(a2.get(reverse('support_agent_inbox')).context['chats']), 0)
        self.assertEqual(a2.get(reverse('support_agent_chat', args=[chat.pk])).status_code, 404)

    def test_agent_redirected_from_user_chat_and_empty_chats_hidden(self):
        a = self.login(self.a1)
        self.assertRedirects(a.get(reverse('support_chat')), reverse('support_agent_inbox'))
        self.login(self.stu).get(reverse('support_chat'))            # گفتگوی خالی ساخته می‌شود
        self.assertEqual(len(a.get(reverse('support_agent_inbox')).context['chats']), 0)

    def test_rate_limit(self):
        u = self.login(self.stu)
        for i in range(12):
            u.post(reverse('support_chat'), {'body': f'پیام {i}'})
        self.assertEqual(SupportMessage.objects.count(), 10)

    def test_admin_config_page(self):
        su = User.objects.create_superuser('root', password='pw12345!x')
        c = self.login(su)
        r = c.get(reverse('admin:support_supportconfig_changelist'), follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'ادمین‌های پشتیبانی')
        self.assertEqual(c.get(reverse('admin:support_supportchat_changelist')).status_code, 200)
