(function () {
  var s = document.currentScript, d = s.dataset;
  var supported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;

  function csrf() {
    var m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }
  function key(v) {
    var pad = '='.repeat((4 - v.length % 4) % 4);
    var raw = atob((v + pad).replace(/-/g, '+').replace(/_/g, '/'));
    var a = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) a[i] = raw.charCodeAt(i);
    return a;
  }
  function post(url, body) {
    return fetch(url, {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf()}, body: JSON.stringify(body || {})});
  }
  function register() {
    return navigator.serviceWorker.register(d.sw, {scope: '/'}).then(function () { return navigator.serviceWorker.ready; });
  }
  // اگر اشتراک قدیمی با کلید دیگری ساخته شده باشد، پاک و دوباره ساخته می‌شود
  function sameKey(sub, k) {
    var cur = sub.options && sub.options.applicationServerKey;
    if (!cur) return true;
    var a = new Uint8Array(cur);
    if (a.length !== k.length) return false;
    for (var i = 0; i < a.length; i++) if (a[i] !== k[i]) return false;
    return true;
  }
  function subscribe(reg) {
    var k = key(d.key);
    var make = function () { return reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: k}); };
    return reg.pushManager.getSubscription().then(function (sub) {
      if (!sub) return make();
      return sameKey(sub, k) ? sub : sub.unsubscribe().then(make);
    });
  }
  function send(sub) {
    return post(d.subscribe, sub.toJSON()).then(function (r) {
      if (!r.ok) throw new Error('server');
      return sub;
    });
  }

  window.AskPush = {
    supported: supported,
    post: post,
    state: function () {
      if (!supported) return Promise.resolve('unsupported');
      if (Notification.permission === 'denied') return Promise.resolve('denied');
      return navigator.serviceWorker.getRegistration('/')
        .then(function (r) { return r ? r.pushManager.getSubscription() : null; })
        .then(function (sub) { return sub && Notification.permission === 'granted' ? 'on' : 'off'; });
    },
    enable: function () {
      if (!supported) return Promise.reject(new Error('unsupported'));
      return Notification.requestPermission().then(function (p) {
        if (p !== 'granted') throw new Error(p);
        return register();
      }).then(subscribe).then(send);
    },
    disable: function () {
      if (!supported) return Promise.resolve();
      return navigator.serviceWorker.getRegistration('/').then(function (r) {
        return r ? r.pushManager.getSubscription() : null;
      }).then(function (sub) {
        if (!sub) return;
        return post(d.unsubscribe, {endpoint: sub.endpoint}).then(function () { return sub.unsubscribe(); });
      });
    }
  };

  // نوار درخواست اجازه (مرورگر اجازه نمی‌دهد صفحه خودکار اجازه بگیرد؛ کاربر باید کلیک کند)
  function banner() {
    if (!supported || Notification.permission !== 'default' || d.enabled !== '1') return;
    try { if (Date.now() - (+localStorage.getItem('askprof_push_later') || 0) < 7 * 864e5) return; } catch (e) {}
    var b = document.createElement('div');
    b.className = 'askbar';
    var p = document.createElement('span');
    p.textContent = 'می‌خواهی با رسیدن پیام جدید، حتی وقتی مرورگر بسته است، اعلان بگیری؟';
    var y = document.createElement('button');
    y.className = 'btn'; y.textContent = 'بله، فعال کن';
    var n = document.createElement('button');
    n.className = 'linkbtn'; n.textContent = 'بعداً';
    y.onclick = function () { window.AskPush.enable().then(function () { b.remove(); }, function () { b.remove(); }); };
    n.onclick = function () {
      try { localStorage.setItem('askprof_push_later', String(Date.now())); } catch (e) {}
      b.remove();
    };
    b.appendChild(p); b.appendChild(y); b.appendChild(n);
    document.body.insertBefore(b, document.body.firstChild);
  }

  // حضور: فقط وقتی تب سایت دیده می‌شود و پنجره فعال است، «در سایت» حساب می‌شود
  function here() { return document.visibilityState === 'visible'; }
  function ping() { if (here()) post(d.ping).catch(function () {}); }
  function leave() {
    try {
      var m = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
      if (!m || !navigator.sendBeacon) return;
      var f = new FormData();
      f.append('csrfmiddlewaretoken', decodeURIComponent(m[1]));
      navigator.sendBeacon(d.leave, f);
    } catch (e) {}
  }

  if (supported && Notification.permission === 'granted') {
    register().then(subscribe).then(send).catch(function () {});   // همگام‌سازی خودکار اشتراک
  }
  banner();

  if (d.enabled === '1') {
    ping();
    setInterval(ping, 15000);
    window.addEventListener('focus', ping);
    window.addEventListener('pagehide', leave);
    document.addEventListener('visibilitychange', function () { document.hidden ? leave() : ping(); });
  }
})();