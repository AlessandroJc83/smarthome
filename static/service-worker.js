self.addEventListener("push", (event) => {
  let data = { title: "SmartHome", body: "Nouvelle alerte de la maison." };
  try {
    if (event.data) data = { ...data, ...event.data.json() };
  } catch (_) {
    if (event.data) data.body = event.data.text();
  }
  event.waitUntil(self.registration.showNotification(data.title, {
    body: data.body,
    icon: "/static/icon.svg",
    badge: "/static/icon.svg",
    tag: "smarthome-alert",
    renotify: true,
    data: { url: "/" },
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(clients.matchAll({ type: "window", includeUncontrolled: true }).then((windows) => {
    for (const windowClient of windows) {
      if ("focus" in windowClient) return windowClient.focus();
    }
    return clients.openWindow(event.notification.data?.url || "/");
  }));
});
