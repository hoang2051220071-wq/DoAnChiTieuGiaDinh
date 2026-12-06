// Chỉ hỗ trợ thông báo mất kết nối; không lưu trang tài chính cá nhân trong cache.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", event => event.waitUntil(self.clients.claim()));
self.addEventListener("fetch", event => {
  if (event.request.mode !== "navigate" || event.request.method !== "GET") return;
  event.respondWith(fetch(event.request).catch(() => new Response(
    '<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Sổ Nhà</title><body style="font:18px system-ui;padding:24px;background:#f4f7f4;color:#163a33"><h1>Sổ Nhà</h1><p>Chưa có kết nối Internet. Hãy kết nối lại để xem dữ liệu và lưu khoản thu chi.</p><a href="/vi/">Thử lại</a></body></html>',
    {headers: {"Content-Type":"text/html; charset=utf-8", "Cache-Control":"no-store"}}
  )));
});
