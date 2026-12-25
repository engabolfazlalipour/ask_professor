self.addEventListener('install', function () { self.skipWaiting(); });
self.addEventListener('activate', function (e) { e.waitUntil(self.clients.claim()); });

self.addEventListener('push', function (event) {
  var d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) {}
  event.waitUntil(
    self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(function (list) {
      // اگر کاربر همین الان در سایت است اعلان نمایش داده نمی‌شود (به‌جز «تست اعلان»)
      var inSite = list.some(function (c) { return c.visibilityState === 'visible' && c.focused; });
      if (inSite && !d.force) return;
      return self.registration.showNotification(d.title || 'پیام جدید', {
        body: d.body || '',
        tag: d.tag || 'ticket',
        dir: 'rtl',
        lang: 'fa',
        data: {url: d.url || '/'}
      });
    })
  );
});

self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  var url = (event.notification.data && event.notification.data.url) || '/';
  event.waitUntil(self.clients.matchAll({type: 'window', includeUncontrolled: true}).then(function (list) {
    for (var i = 0; i < list.length; i++) {
      if ('focus' in list[i]) {
        return list[i].focus().then(function (c) { return c && 'navigate' in c ? c.navigate(url) : null; });
      }
    }
    return self.clients.openWindow(url);
  }));
});
