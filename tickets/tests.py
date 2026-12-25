import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from tickets.models import Category, Message, Ticket

TMP = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TMP)
class TicketFlow(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.c1 = Category.objects.create(name='امتحان', order=1)
        cls.c2 = Category.objects.create(name='پروژه', order=2)
        mk = lambda u, role, ok=True: User.objects.create_user(u, password='pw12345!x', first_name=u, role=role, is_approved=ok)
        cls.s1, cls.s2 = mk('stu1', 'student'), mk('stu2', 'student')
        cls.p1, cls.p2 = mk('prof1', 'professor'), mk('prof2', 'professor')
        cls.pend = mk('pend', 'professor', ok=False)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def login(self, username):
        c = self.client_class()
        assert c.login(username=username, password='pw12345!x')
        return c

    def new_ticket(self, client, prof=None, cat=None, subject='سؤال', body='متن', **extra):
        return client.post(reverse('ticket_new'), {'professor': (prof or self.p1).pk, 'category': (cat or self.c1).pk,
                                                   'subject': subject, 'body': body, **extra})

    # ---------- حساب‌ها ----------
    def test_student_signup_national_code_is_password(self):
        code = '0499370899'
        r = self.client.post(reverse('signup_student'), {'first_name': 'الف', 'last_name': 'ب', 'national_code': code})
        self.assertEqual(r.status_code, 302)
        u = User.objects.get(username=code)
        self.assertEqual((u.role, u.is_approved), ('student', True))
        self.assertTrue(u.check_password(code))
        # ورود با کد ملی (حتی با ارقام فارسی)
        r = self.client_class().post(reverse('login'), {'username': '۰۴۹۹۳۷۰۸۹۹', 'password': code})
        self.assertEqual(r.status_code, 302)
        # کد ملی نامعتبر یا تکراری
        for bad in ('1234567890', '0499370898', 'abc', code):
            r = self.client_class().post(reverse('signup_student'), {'first_name': 'a', 'last_name': 'b', 'national_code': bad})
            self.assertEqual(r.status_code, 200)
        self.assertEqual(User.objects.filter(username=code).count(), 1)

    def test_ostadyar_email_unique_auto(self):
        a = User.objects.create_user('Ali', password='x')
        b = User.objects.create_user('ali', password='x')
        self.assertEqual(a.ostadyar_email, 'ali@ostadyar.local')
        self.assertNotEqual(a.ostadyar_email, b.ostadyar_email)
        a.first_name = 'تغییر'; a.save()
        self.assertEqual(User.objects.get(pk=a.pk).ostadyar_email, 'ali@ostadyar.local')

    def test_professor_needs_approval(self):
        code = '0013542419'
        r = self.client.post(reverse('signup_professor'), {'first_name': 'ا', 'last_name': 'ب', 'national_code': code})
        self.assertRedirects(r, reverse('signup_pending'))
        u = User.objects.get(username=code)
        self.assertFalse(u.is_approved)
        r = self.client_class().post(reverse('login'), {'username': code, 'password': code})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'تأیید نشده')
        User.objects.filter(pk=u.pk).update(is_approved=True)
        r = self.client_class().post(reverse('login'), {'username': code, 'password': code})
        self.assertEqual(r.status_code, 302)

    # ---------- تیکت ----------
    def test_destination_only_approved_professors(self):
        s = self.login('stu1')
        r = s.get(reverse('ticket_new'))
        qs = r.context['form'].fields['professor'].queryset
        self.assertEqual(set(qs), {self.p1, self.p2})
        r = self.new_ticket(s, prof=self.pend)           # استاد تأییدنشده
        self.assertEqual(r.status_code, 200); self.assertEqual(Ticket.objects.count(), 0)
        r = s.post(reverse('ticket_new'), {'professor': self.s2.pk, 'category': self.c1.pk, 'subject': 'x', 'body': 'y'})
        self.assertEqual(Ticket.objects.count(), 0)       # دانشجو نمی‌تواند مقصد باشد

    def test_conversation_never_closes(self):
        s, p = self.login('stu1'), self.login('prof1')
        self.new_ticket(s)
        t = Ticket.objects.get()
        self.assertEqual(t.status, Ticket.WAITING)
        p.post(reverse('ticket_detail', args=[t.pk]), {'body': 'پاسخ استاد'})
        t.refresh_from_db(); self.assertEqual(t.status, Ticket.ANSWERED)
        s.post(reverse('ticket_detail', args=[t.pk]), {'body': 'ادامه گفتگو'})
        p.post(reverse('ticket_detail', args=[t.pk]), {'body': 'پاسخ دوم'})
        s.post(reverse('ticket_detail', args=[t.pk]), {'body': 'و باز سؤال'})
        t.refresh_from_db()
        self.assertEqual(t.messages.count(), 5)
        self.assertEqual(t.status, Ticket.WAITING)
        r = s.get(reverse('ticket_detail', args=[t.pk]))
        self.assertContains(r, 'و باز سؤال'); self.assertContains(r, 'پاسخ دوم')
        self.assertContains(r, 'بازگشت به صندوق')

    def test_unread_and_poll(self):
        s, p = self.login('stu1'), self.login('prof1')
        self.new_ticket(s); t = Ticket.objects.get()
        self.assertEqual(p.get(reverse('inbox')).context['sb']['unread'], 1)
        r = p.get(reverse('ticket_detail', args=[t.pk]))
        self.assertEqual(p.get(reverse('inbox')).context['sb']['unread'], 0)
        last = r.context['last_id']
        p.post(reverse('ticket_detail', args=[t.pk]), {'body': 'سلام'})
        d = s.get(reverse('ticket_poll', args=[t.pk]) + f'?after={last}').json()
        self.assertIn('سلام', d['html']); self.assertGreater(d['last_id'], last)
        self.assertEqual(s.get(reverse('ticket_poll', args=[t.pk]) + f'?after={d["last_id"]}').json()['html'], '')
        self.assertEqual(Message.objects.filter(is_read=False).count(), 0)

    # ---------- دسترسی ----------
    def test_access_control(self):
        s1, s2, p1, p2 = (self.login(u) for u in ('stu1', 'stu2', 'prof1', 'prof2'))
        self.new_ticket(s1); t = Ticket.objects.get()
        for other in (s2, p2):
            self.assertEqual(other.get(reverse('ticket_detail', args=[t.pk])).status_code, 404)
            self.assertEqual(other.get(reverse('ticket_poll', args=[t.pk])).status_code, 404)
            self.assertEqual(other.post(reverse('ticket_toggle', args=[t.pk, 'starred'])).status_code, 404)
            self.assertEqual(other.post(reverse('ticket_detail', args=[t.pk]), {'body': 'نفوذ'}).status_code, 404)
        self.assertEqual(Message.objects.count(), 1)
        self.assertEqual(self.client_class().get(reverse('ticket_detail', args=[t.pk])).status_code, 302)
        self.assertEqual(len(s2.get(reverse('inbox')).context['tickets']), 0)

    def test_attachments(self):
        s, p, s2 = self.login('stu1'), self.login('prof1'), self.login('stu2')
        ok = SimpleUploadedFile('report.pdf', b'%PDF-1.4 x', content_type='application/pdf')
        self.new_ticket(s, attachment=ok)
        m = Message.objects.get(); self.assertEqual(m.original_name, 'report.pdf')
        self.assertNotIn('report', m.attachment.name)     # نام تصادفی روی دیسک
        r = p.get(reverse('attachment', args=[m.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn('attachment', r['Content-Disposition']); self.assertEqual(r['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(s2.get(reverse('attachment', args=[m.pk])).status_code, 404)
        bad = SimpleUploadedFile('evil.exe', b'MZ')
        self.new_ticket(s, subject='b', attachment=bad)
        self.assertEqual(Ticket.objects.count(), 1)
        with override_settings(ATTACHMENT_MAX_MB=0):
            big = SimpleUploadedFile('a.pdf', b'x' * 10)
            self.new_ticket(s, subject='c', attachment=big)
        self.assertEqual(Ticket.objects.count(), 1)

    # ---------- صندوق‌ها ----------
    def test_professor_inbox_grouped_by_category(self):
        s, p = self.login('stu1'), self.login('prof1')
        self.new_ticket(s, cat=self.c2, subject='پروژه الف')
        self.new_ticket(s, cat=self.c1, subject='امتحان الف')
        html = p.get(reverse('inbox')).content.decode()
        self.assertLess(html.index('class="grp">امتحان'), html.index('class="grp">پروژه'))
        self.assertIn('class="grp">امتحان', html)
        only = p.get(reverse('inbox') + f'?cat={self.c2.pk}').context['tickets']
        self.assertEqual([t.subject for t in only], ['پروژه الف'])
        self.assertEqual(len(p.get(reverse('inbox') + '?q=امتحان').context['tickets']), 1)
        cats = {c.name: c.unread for c in p.get(reverse('inbox')).context['sb']['cats']}
        self.assertEqual((cats['امتحان'], cats['پروژه']), (1, 1))
        self.assertNotContains(s.get(reverse('inbox')), 'class="grp"')   # دانشجو فهرست تخت می‌بیند

    def test_star_archive(self):
        s, p = self.login('stu1'), self.login('prof1')
        self.new_ticket(s); t = Ticket.objects.get()
        p.post(reverse('ticket_toggle', args=[t.pk, 'starred']), {'next': 'http://evil.com/'})
        r = p.post(reverse('ticket_toggle', args=[t.pk, 'archived']), {'next': 'http://evil.com/'})
        self.assertEqual(r['Location'], reverse('inbox'))   # next بیرونی نادیده گرفته شد
        t.refresh_from_db()
        self.assertTrue(t.professor_starred and t.professor_archived and not t.student_starred)
        self.assertEqual(len(p.get(reverse('inbox')).context['tickets']), 0)
        self.assertEqual(len(p.get(reverse('box', args=['archived'])).context['tickets']), 1)
        self.assertEqual(len(p.get(reverse('box', args=['starred'])).context['tickets']), 0)  # بایگانی‌شده
        s.post(reverse('ticket_detail', args=[t.pk]), {'body': 'پیام جدید'})   # بازگشت به صندوق
        t.refresh_from_db(); self.assertFalse(t.professor_archived)
        self.assertEqual(len(p.get(reverse('box', args=['starred'])).context['tickets']), 1)
        self.assertEqual(len(p.get(reverse('box', args=['unread'])).context['tickets']), 1)
        self.assertEqual(p.get(reverse('box', args=['nope'])).status_code, 404)

    def test_ticket_throttle(self):
        s = self.login('stu1')
        for i in range(10):
            self.new_ticket(s, subject=f's{i}')
        self.new_ticket(s, subject='11')
        self.assertEqual(Ticket.objects.count(), 10)

    def test_shamsi(self):
        from django.utils import timezone
        from tickets.templatetags.jalali import shamsi
        self.assertRegex(shamsi(timezone.now()), r'^۱۴\d\d/\d\d/\d\d - \d\d:\d\d$')

    def test_professor_can_start_conversation(self):
        p, s = self.login('prof1'), self.login('stu1')
        self.assertEqual(p.get(reverse('ticket_new')).status_code, 200)
        r = p.post(reverse('ticket_new'), {'student': self.s1.pk, 'category': self.c1.pk, 'subject': 'اطلاعیه', 'body': 'سلام'})
        t = Ticket.objects.get()
        self.assertRedirects(r, reverse('ticket_detail', args=[t.pk]))
        self.assertEqual((t.student, t.professor), (self.s1, self.p1))
        self.assertEqual(s.get(reverse('inbox')).context['sb']['unread'], 1)      # دانشجو پیام نخوانده دارد
        s.post(reverse('ticket_detail', args=[t.pk]), {'body': 'ممنون'})           # و می‌تواند پاسخ بدهد
        self.assertEqual(t.messages.count(), 2)
        r = p.post(reverse('ticket_new'), {'student': self.p2.pk, 'category': self.c1.pk, 'subject': 'x', 'body': 'y'})
        self.assertEqual(Ticket.objects.count(), 1)                                # مقصد استاد دیگر مجاز نیست
        self.assertEqual(self.login('stu2').get(reverse('ticket_detail', args=[t.pk])).status_code, 404)


# ---------- تنظیمات، حضور و اعلان ویندوز ----------
import json
from datetime import timedelta
from unittest import mock

from django.utils import timezone

from tickets import push
from tickets.models import PushSubscription

FCM = 'https://fcm.googleapis.com/fcm/send/abc123'


@override_settings(MEDIA_ROOT=TMP)
class PushAndSettings(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Category.objects.create(name='پروژه')
        cls.s = User.objects.create_user('stu', password='pw12345!x', first_name='دانشجو')
        cls.p = User.objects.create_user('prof', password='pw12345!x', first_name='استاد', role='professor')

    def cl(self, u):
        c = self.client_class()
        assert c.login(username=u, password='pw12345!x')
        return c

    def sub(self, c, endpoint=FCM):
        return c.post(reverse('push_subscribe'), json.dumps({'endpoint': endpoint, 'keys': {'p256dh': 'k', 'auth': 'a'}}),
                      content_type='application/json')

    def test_settings_toggle(self):
        c = self.cl('stu')
        self.assertContains(c.get(reverse('settings')), 'اعلان پیام جدید')
        c.post(reverse('settings'), {})                       # تیک نخورده = خاموش
        self.s.refresh_from_db(); self.assertFalse(self.s.notifications_enabled)
        c.post(reverse('settings'), {'notifications_enabled': 'on'})
        self.s.refresh_from_db(); self.assertTrue(self.s.notifications_enabled)
        self.assertEqual(self.client_class().get(reverse('settings')).status_code, 302)

    def test_no_in_page_notification_assets(self):
        with override_settings(VAPID_PUBLIC_KEY='pub', VAPID_PRIVATE_KEY='priv'):
            html = self.cl('stu').get(reverse('inbox')).content.decode()
        self.assertIn('js/push.js', html); self.assertNotIn('notify.js', html)

    def test_subscribe_validation(self):
        c = self.cl('stu')
        self.assertEqual(self.sub(c).status_code, 200)
        self.assertEqual(PushSubscription.objects.count(), 1)
        self.assertEqual(self.sub(c, 'https://evil.example.com/x').status_code, 400)      # دامنه غیرمجاز
        self.assertEqual(self.sub(c, 'http://fcm.googleapis.com/x').status_code, 400)     # http
        self.assertEqual(self.sub(c, 'https://fcm.googleapis.com.evil.com/x').status_code, 400)
        self.assertEqual(c.post(reverse('push_subscribe'), 'not json', content_type='application/json').status_code, 400)
        self.assertEqual(PushSubscription.objects.count(), 1)
        self.assertEqual(self.client_class().post(reverse('push_subscribe')).status_code, 302)
        # همان دستگاه با حساب دیگر: اشتراک منتقل می‌شود
        self.sub(self.cl('prof')); self.assertEqual(PushSubscription.objects.get().user, self.p)
        self.cl('prof').post(reverse('push_unsubscribe'), json.dumps({'endpoint': FCM}), content_type='application/json')
        self.assertEqual(PushSubscription.objects.count(), 0)

    def test_presence(self):
        c = self.cl('stu')
        self.assertFalse(push.user_is_present(self.s))
        c.post(reverse('presence_ping')); self.s.refresh_from_db()
        self.assertTrue(push.user_is_present(self.s))
        c.post(reverse('presence_leave')); self.s.refresh_from_db()
        self.assertFalse(push.user_is_present(self.s))
        User.objects.filter(pk=self.s.pk).update(last_seen=timezone.now() - timedelta(seconds=120))
        self.s.refresh_from_db(); self.assertFalse(push.user_is_present(self.s))
        self.assertEqual(c.get(reverse('presence_ping')).status_code, 405)

    def _ticket_msg(self, sender):
        t = Ticket.objects.create(student=self.s, professor=self.p, category=self.cat, subject='موضوع')
        return t, t.add_message(sender, 'متن پیام برای اعلان')

    def test_push_only_when_absent_and_enabled(self):
        t, m = self._ticket_msg(self.s)                       # پیام دانشجو؛ گیرنده استاد
        with mock.patch('tickets.push.send_to_user') as send:
            push._send_for_message(m.pk)
            self.assertEqual(send.call_count, 1)              # غایب و روشن: ارسال
            payload = send.call_args[0][1]
            self.assertEqual(send.call_args[0][0], self.p)
            self.assertEqual(payload['url'], reverse('ticket_detail', args=[t.pk]))
            self.assertEqual(payload['tag'], f'msg-{m.pk}')
            User.objects.filter(pk=self.p.pk).update(last_seen=timezone.now())     # حاضر در سایت
            push._send_for_message(m.pk); self.assertEqual(send.call_count, 1)
            User.objects.filter(pk=self.p.pk).update(last_seen=None, notifications_enabled=False)   # خاموش
            push._send_for_message(m.pk); self.assertEqual(send.call_count, 1)

    def test_add_message_starts_background_push_only_with_keys(self):
        with mock.patch('tickets.push.threading.Thread') as th:
            with override_settings(VAPID_PUBLIC_KEY='', VAPID_PRIVATE_KEY=''):
                with self.captureOnCommitCallbacks(execute=True):
                    self._ticket_msg(self.s)
                th.assert_not_called()
            with override_settings(VAPID_PUBLIC_KEY='pub', VAPID_PRIVATE_KEY='priv'):
                with self.captureOnCommitCallbacks(execute=True):
                    self._ticket_msg(self.p)
            th.assert_called_once()

    def test_push_test_endpoint(self):
        c = self.cl('stu')
        with override_settings(VAPID_PUBLIC_KEY='', VAPID_PRIVATE_KEY=''):
            self.assertEqual(c.post(reverse('push_test')).json()['error'], 'no_keys')
        with override_settings(VAPID_PUBLIC_KEY='pub', VAPID_PRIVATE_KEY='priv'):
            with mock.patch('tickets.views.send_to_user', return_value=(1, 0)) as send:
                self.assertEqual(c.post(reverse('push_test')).json()['sent'], 1)
            self.assertTrue(send.call_args[0][1]['force'])

    def test_service_worker_file(self):
        r = self.client.get('/sw.js')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Service-Worker-Allowed'], '/')
        self.assertIn('application/javascript', r['Content-Type'])
        body = b''.join(r.streaming_content).decode()
        self.assertIn('visibilityState', body); self.assertIn('notificationclick', body)


# ---------- حذف تیکت، محدودیت ورود، استقرار ----------
from django.core.cache import cache


@override_settings(MEDIA_ROOT=TMP)
class DeleteAndDeploy(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Category.objects.create(name='سایر')
        mk = lambda u, role='student': User.objects.create_user(u, password='pw12345!x', first_name=u, role=role)
        cls.s, cls.p, cls.other = mk('stu'), mk('prof', 'professor'), mk('other')

    def setUp(self):
        cache.clear()

    def cl(self, u, pw='pw12345!x'):
        c = self.client_class()
        assert c.login(username=u, password=pw)
        return c

    def ticket(self, attach=None):
        t = Ticket.objects.create(student=self.s, professor=self.p, category=self.cat, subject='موضوع')
        t.add_message(self.s, 'سلام', attach)
        return t

    def test_delete_only_for_self_until_new_message(self):
        t = self.ticket(); s, p = self.cl('stu'), self.cl('prof')
        r = s.post(reverse('ticket_delete', args=[t.pk]), {'next': 'http://evil.com/'})
        self.assertEqual(r['Location'], reverse('inbox'))
        t.refresh_from_db(); self.assertTrue(t.student_deleted and not t.professor_deleted)
        self.assertEqual(len(s.get(reverse('inbox')).context['tickets']), 0)
        self.assertEqual(s.get(reverse('ticket_detail', args=[t.pk])).status_code, 404)
        self.assertEqual(s.get(reverse('ticket_poll', args=[t.pk])).status_code, 404)
        self.assertEqual(len(p.get(reverse('inbox')).context['tickets']), 1)           # طرف مقابل سالم
        self.assertEqual(p.get(reverse('ticket_detail', args=[t.pk])).status_code, 200)
        p.post(reverse('ticket_detail', args=[t.pk]), {'body': 'پاسخ'})
        t.refresh_from_db(); self.assertFalse(t.student_deleted)                        # پیام جدید تیکت را برمی‌گرداند
        self.assertEqual(len(s.get(reverse('inbox')).context['tickets']), 1)
        self.assertEqual(s.get(reverse('ticket_detail', args=[t.pk])).status_code, 200)
        self.assertEqual(self.cl('other').post(reverse('ticket_delete', args=[t.pk])).status_code, 404)
        self.assertEqual(s.get(reverse('ticket_delete', args=[t.pk])).status_code, 405)

    def test_deleted_ticket_not_counted_or_downloadable(self):
        f = SimpleUploadedFile('a.pdf', b'%PDF-1.4', content_type='application/pdf')
        t = self.ticket(f); m = t.messages.get(); p = self.cl('prof')
        self.assertEqual(p.get(reverse('inbox')).context['sb']['unread'], 1)
        self.assertEqual(p.get(reverse('attachment', args=[m.pk])).status_code, 200)
        p.post(reverse('ticket_delete', args=[t.pk]))
        self.assertEqual(p.get(reverse('inbox')).context['sb']['unread'], 0)
        self.assertEqual(p.get(reverse('attachment', args=[m.pk])).status_code, 404)
        self.assertEqual(self.cl('stu').get(reverse('attachment', args=[m.pk])).status_code, 200)

    def test_no_push_for_user_who_deleted(self):
        t = self.ticket()
        Ticket.objects.filter(pk=t.pk).update(professor_deleted=True)
        with mock.patch('tickets.push.send_to_user') as send:
            push._send_for_message(t.messages.get().pk)
            send.assert_not_called()

    def test_login_throttle(self):
        c = self.client_class()
        for _ in range(5):
            self.assertEqual(c.post(reverse('login'), {'username': 'stu', 'password': 'bad'}).status_code, 200)
        r = c.post(reverse('login'), {'username': 'stu', 'password': 'pw12345!x'})     # رمز درست هم رد می‌شود
        self.assertEqual(r.status_code, 429); self.assertContains(r, 'تلاش‌های ناموفق', status_code=429)
        cache.clear()
        self.assertEqual(self.client_class().post(reverse('login'), {'username': 'stu', 'password': 'pw12345!x'}).status_code, 302)

    def test_x_accel_redirect(self):
        f = SimpleUploadedFile('r.pdf', b'%PDF-1.4', content_type='application/pdf')
        t = self.ticket(f); m = t.messages.get()
        with override_settings(USE_X_ACCEL_REDIRECT=True):
            r = self.cl('prof').get(reverse('attachment', args=[m.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r['X-Accel-Redirect'].startswith('/protected-media/attachments/'))
        self.assertIn('attachment', r['Content-Disposition']); self.assertEqual(r.content, b'')
        self.assertEqual(self.cl('other').get(reverse('attachment', args=[m.pk])).status_code, 404)

    def test_healthz(self):
        self.assertContains(self.client.get('/healthz/'), 'ok')
