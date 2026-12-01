let currentState = null;

const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[character]));

async function api(path, body) {
  const response = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? {} : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await response.json();
  if (response.status === 401 && path !== "/api/login") {
    showLogin();
    throw new Error("Votre session a expiré. Reconnectez-vous.");
  }
  if (!response.ok) throw new Error(data.error || "Une erreur est survenue.");
  return data;
}

function showLogin() {
  $("#appShell").hidden = true;
  $("#loginScreen").hidden = false;
  setTimeout(() => $("#password").focus(), 0);
}

function showApp() {
  $("#loginScreen").hidden = true;
  $("#appShell").hidden = false;
}

async function checkSession() {
  try {
    const session = await api("/api/session");
    if (!session.authenticated) return showLogin();
    showApp();
    if (!session.push_ready) {
      $("#notifyLabel").textContent = "Notifications à configurer";
      $("#notify").title = "Les clés de notification doivent être configurées sur le serveur.";
    }
    await loadState();
  } catch (error) {
    showLogin();
  }
}

async function loadState() {
  try {
    render(await api("/api/state"));
  } catch (error) {
    if (error.message) console.warn(error.message);
  }
}

async function act(action, extra = {}) {
  try {
    render(await api("/api/action", { action, ...extra }));
  } catch (error) {
    if (error.message) window.alert(error.message);
  }
}

function render(state) {
  currentState = state;
  $("#temp").textContent = state.temperature;
  $("#thermostatTemp").textContent = state.temperature;
  $("#targetTemp").textContent = state.temperature;
  $("#heatStatus").textContent = state.heating ? "Chauffage en marche" : "En attente";
  $("#auto").textContent = state.heating_auto ? "Activé" : "Désactivé";
  $("#heatBtn").classList.toggle("on", state.heating);
  $("#alarm").textContent = state.alarm ? "ACTIVÉE" : "DÉSACTIVÉE";
  $("#alarm").classList.toggle("armed", state.alarm);
  $("#alarmSummary").textContent = state.alarm ? "Activée" : "Désactivée";
  $("#securityHint").textContent = state.alarm ? "Protection active" : "Alarme en veille";
  $("#alarmTitle").textContent = state.alarm ? "Votre maison est protégée" : "Votre maison est en veille";
  $("#alarmDescription").textContent = state.alarm ? "Une alerte sera envoyée en cas d’intrusion." : "Activez l’alarme avant de partir.";
  $("#alarmSymbol").textContent = state.alarm ? "✓" : "◈";
  $("#alarmSymbol").parentElement.classList.toggle("armed", state.alarm);
  $("#alarmBtn").textContent = state.alarm ? "Désactiver l’alarme" : "Activer l’alarme";
  $("#alarmBtn").classList.toggle("armed", state.alarm);

  const activeAlerts = [];
  if (state.intrusion) activeAlerts.push(state.alarm ? "Intrusion détectée · alarme active" : "Intrusion simulée · alarme désactivée, aucune notification envoyée");
  if (state.smoke) activeAlerts.push("Fumée détectée (simulation)");
  if (state.water_leak) activeAlerts.push("Fuite d’eau détectée (simulation)");
  $("#alerts").textContent = activeAlerts.join(" · ");
  $("#alerts").hidden = activeAlerts.length === 0;

  const lightCount = Object.values(state.lights).filter(Boolean).length;
  $("#lightsCount").textContent = lightCount;
  Object.entries(state.lights).forEach(([room, on]) => {
    const label = $(`#light-${room}`);
    if (label) {
      label.textContent = `${on ? "● Allumée" : "○ Éteinte"}`;
      label.classList.toggle("is-on", on);
    }
    const button = document.querySelector(`[data-light="${CSS.escape(room)}"]`);
    if (button) {
      button.classList.toggle("is-on", on);
      button.querySelector("span").textContent = on ? "Éteindre" : "Allumer";
    }
  });
  Object.entries(state.shutters).forEach(([room, value]) => {
    const label = $(`#shutter-${room}`);
    if (label) label.textContent = `Volet ${value}`;
    const button = document.querySelector(`[data-shutter="${CSS.escape(room)}"]`);
    if (button) button.querySelector("span").textContent = value === "ouvert" ? "Fermer volet" : "Ouvrir volet";
  });

  $("#absence").textContent = state.absence ? "Désactiver le mode absence" : "Activer le mode absence →";
  $("#absenceText").textContent = state.absence ? "Mode actif" : "";
  $("#events").innerHTML = state.events.length
    ? state.events.map((event) => `<div class="event ${event.kind === "alert" ? "alert" : ""}"><span class="event-mark"></span><time>${escapeHtml(event.time)}</time><span>${escapeHtml(event.message)}</span></div>`).join("")
    : '<p class="muted">Aucun événement pour le moment.</p>';
}

function base64ToBytes(key) {
  const padding = "=".repeat((4 - key.length % 4) % 4);
  const raw = atob((key + padding).replace(/-/g, "+").replace(/_/g, "/"));
  return Uint8Array.from([...raw].map((character) => character.charCodeAt(0)));
}

$("#loginForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("#loginError").textContent = "";
  try {
    await api("/api/login", { password: $("#password").value });
    $("#password").value = "";
    showApp();
    await loadState();
  } catch (error) {
    $("#loginError").textContent = error.message;
  }
});

$("#logout").addEventListener("click", async () => {
  try { await api("/api/logout", {}); } finally { showLogin(); }
});
document.querySelectorAll("[data-light]").forEach((button) => button.addEventListener("click", () => act("toggle_light", { name: button.dataset.light })));
document.querySelectorAll("[data-shutter]").forEach((button) => button.addEventListener("click", () => act("toggle_shutter", { name: button.dataset.shutter })));
$("#down").addEventListener("click", () => act("temperature", { value: currentState.temperature - 1 }));
$("#up").addEventListener("click", () => act("temperature", { value: currentState.temperature + 1 }));
$("#heatBtn").addEventListener("click", () => act("toggle_heating"));
$("#autoBtn").addEventListener("click", () => act("toggle_heating_auto"));
$("#alarmBtn").addEventListener("click", () => act("toggle_alarm"));
$("#intrusion").addEventListener("click", () => act("intrusion"));
$("#resetAlarm").addEventListener("click", () => act("reset_alarm"));
$("#smoke").addEventListener("click", () => act("toggle_smoke"));
$("#water").addEventListener("click", () => act("toggle_water"));
$("#absence").addEventListener("click", () => act("toggle_absence"));
$("#reset").addEventListener("click", () => {
  if (window.confirm("Réinitialiser la démonstration ?")) act("reset_all");
});

$("#notify").addEventListener("click", async () => {
  try {
    if (!("serviceWorker" in navigator) || !("PushManager" in window) || !("Notification" in window)) {
      throw new Error("Ce navigateur ne prend pas en charge les notifications push.");
    }
    if (!window.SMART_HOME_VAPID_PUBLIC_KEY) {
      throw new Error("Les clés de notification ne sont pas encore configurées sur le serveur.");
    }
    if (await Notification.requestPermission() !== "granted") {
      throw new Error("Autorisez les notifications dans les réglages du navigateur.");
    }
    const worker = await navigator.serviceWorker.register("/service-worker.js");
    let subscription = await worker.pushManager.getSubscription();
    if (!subscription) {
      subscription = await worker.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: base64ToBytes(window.SMART_HOME_VAPID_PUBLIC_KEY),
      });
    }
    await api("/api/subscribe", subscription.toJSON());
    $("#notifyLabel").textContent = "Notifications activées";
    window.alert("Ce téléphone est prêt à recevoir les notifications SmartHome.");
  } catch (error) {
    window.alert(error.message);
  }
});

const dateText = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(new Date());
document.querySelector(".welcome-row .eyebrow").innerHTML = `${escapeHtml(dateText.toLocaleUpperCase("fr-FR"))} <span class="eyebrow-dot"></span> VOTRE ESPACE`;
checkSession();
