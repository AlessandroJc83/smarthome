import json
import os
from datetime import datetime
from functools import wraps

from flask import Flask, jsonify, render_template, request, send_from_directory, session
from pywebpush import WebPushException, webpush

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "local-only-change-before-hosting")
ACCESS_PASSWORD = os.environ.get("SMART_HOME_PASSWORD", "maison-demo")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PUBLIC_KEY_FILE = os.path.join(BASE_DIR, "vapid_public_key.txt")
PRIVATE_KEY_FILE = os.environ.get("VAPID_PRIVATE_KEY_FILE", os.path.join(BASE_DIR, "vapid_private.pem"))
SUBSCRIPTIONS_FILE = os.path.join(BASE_DIR, "push_subscriptions.json")

VAPID_PUBLIC_KEY = os.environ.get("VAPID_PUBLIC_KEY", "").strip()
if not VAPID_PUBLIC_KEY and os.path.exists(PUBLIC_KEY_FILE):
    with open(PUBLIC_KEY_FILE, encoding="utf-8") as key_file:
        VAPID_PUBLIC_KEY = key_file.read().strip()
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT", "mailto:admin@example.com")

state = {
    "temperature": 20,
    "heating": False,
    "heating_auto": True,
    "lights": {"Salon": False, "Cuisine": False, "Chambre": False, "Garage": False},
    "shutters": {"Salon": "ouvert", "Chambre": "ouvert"},
    "alarm": False,
    "intrusion": False,
    "absence": False,
    "smoke": False,
    "water_leak": False,
    "events": [],
}


def log(message, kind="info"):
    state["events"].insert(0, {"time": datetime.now().strftime("%H:%M:%S"), "message": message, "kind": kind})
    del state["events"][50:]


def heat():
    if state["heating_auto"]:
        if state["temperature"] < 18:
            state["heating"] = True
        elif state["temperature"] > 21:
            state["heating"] = False


def authenticated(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("authenticated"):
            return jsonify(error="Connexion requise"), 401
        return view(*args, **kwargs)
    return wrapped


def load_subscriptions():
    try:
        with open(SUBSCRIPTIONS_FILE, encoding="utf-8") as data_file:
            return json.load(data_file)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_subscriptions(items):
    with open(SUBSCRIPTIONS_FILE, "w", encoding="utf-8") as data_file:
        json.dump(items, data_file, ensure_ascii=False, indent=2)


def send_push(title, body):
    if not VAPID_PUBLIC_KEY or not os.path.exists(PRIVATE_KEY_FILE):
        app.logger.warning("Push non configuré : clés VAPID manquantes")
        return
    valid = []
    for subscription in load_subscriptions():
        try:
            webpush(
                subscription_info=subscription,
                data=json.dumps({"title": title, "body": body}),
                vapid_private_key=PRIVATE_KEY_FILE,
                vapid_claims={"sub": VAPID_SUBJECT},
            )
            valid.append(subscription)
        except WebPushException as error:
            status = getattr(getattr(error, "response", None), "status_code", None)
            if status not in (404, 410):
                valid.append(subscription)
                app.logger.warning("Envoi push impossible : %s", error)
        except Exception:
            valid.append(subscription)
            app.logger.exception("Erreur pendant l'envoi du push")
    save_subscriptions(valid)


@app.route("/")
def home():
    return render_template("index.html", vapid_public_key=VAPID_PUBLIC_KEY)


@app.route("/service-worker.js")
def service_worker():
    response = send_from_directory(os.path.join(BASE_DIR, "static"), "service-worker.js", mimetype="application/javascript")
    response.headers["Service-Worker-Allowed"] = "/"
    return response


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    if data.get("password") != ACCESS_PASSWORD:
        return jsonify(error="Mot de passe incorrect"), 401
    session.clear()
    session["authenticated"] = True
    session.permanent = True
    return jsonify(ok=True)


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/session")
def get_session():
    return jsonify(authenticated=bool(session.get("authenticated")), push_ready=bool(VAPID_PUBLIC_KEY and os.path.exists(PRIVATE_KEY_FILE)))


@app.get("/api/state")
@authenticated
def get_state():
    return jsonify(state)


@app.post("/api/subscribe")
@authenticated
def subscribe():
    subscription = request.get_json(silent=True)
    if not isinstance(subscription, dict) or "endpoint" not in subscription or "keys" not in subscription:
        return jsonify(error="Abonnement invalide"), 400
    subscriptions = load_subscriptions()
    if not any(item.get("endpoint") == subscription["endpoint"] for item in subscriptions):
        subscriptions.append(subscription)
        save_subscriptions(subscriptions)
    return jsonify(ok=True)


@app.post("/api/action")
@authenticated
def action():
    data = request.get_json(silent=True) or {}
    action_name = data.get("action")
    name = data.get("name")
    message = ""
    kind = "info"
    push = None

    if action_name == "temperature":
        try:
            state["temperature"] = max(5, min(35, int(data["value"])))
        except (ValueError, TypeError, KeyError):
            return jsonify(error="Température invalide"), 400
        heat()
        message = f"Température réglée à {state['temperature']} °C"
    elif action_name == "toggle_light" and name in state["lights"]:
        state["lights"][name] = not state["lights"][name]
        message = f"Lumière {name} {'allumée' if state['lights'][name] else 'éteinte'}"
    elif action_name == "toggle_heating":
        state["heating"] = not state["heating"]
        message = "Chauffage modifié"
    elif action_name == "toggle_heating_auto":
        state["heating_auto"] = not state["heating_auto"]
        heat()
        message = "Mode automatique du chauffage modifié"
    elif action_name == "toggle_shutter" and name in state["shutters"]:
        state["shutters"][name] = "fermé" if state["shutters"][name] == "ouvert" else "ouvert"
        message = f"Volet {name} {state['shutters'][name]}"
    elif action_name == "toggle_alarm":
        state["alarm"] = not state["alarm"]
        if not state["alarm"]:
            state["intrusion"] = False
        message = "Alarme " + ("activée" if state["alarm"] else "désactivée")
    elif action_name == "intrusion":
        state["intrusion"] = True
        message = "Intrusion simulée détectée !"
        kind = "alert"
        if state["alarm"]:
            push = ("SmartHome : intrusion détectée", "L'alarme est active : une intrusion a été détectée.")
        else:
            message += " (alarme désactivée : aucune notification envoyée)"
    elif action_name == "reset_alarm":
        state["intrusion"] = False
        message = "Alarme réinitialisée"
    elif action_name == "toggle_smoke":
        state["smoke"] = not state["smoke"]
        message = "Alerte fumée simulée" if state["smoke"] else "Alerte fumée réinitialisée"
        kind = "alert" if state["smoke"] else "info"
    elif action_name == "toggle_water":
        state["water_leak"] = not state["water_leak"]
        message = "Fuite d'eau simulée détectée" if state["water_leak"] else "Alerte fuite d'eau réinitialisée"
        kind = "alert" if state["water_leak"] else "info"
    elif action_name == "toggle_absence":
        state["absence"] = not state["absence"]
        if state["absence"]:
            for room in state["lights"]:
                state["lights"][room] = False
            for room in state["shutters"]:
                state["shutters"][room] = "fermé"
            state["temperature"] = 17
            state["alarm"] = True
            heat()
            message = "Mode absence activé"
        else:
            message = "Mode absence désactivé"
    elif action_name == "reset_all":
        state.update({
            "temperature": 20, "heating": False, "heating_auto": True,
            "lights": {"Salon": False, "Cuisine": False, "Chambre": False, "Garage": False},
            "shutters": {"Salon": "ouvert", "Chambre": "ouvert"},
            "alarm": False, "intrusion": False, "absence": False, "smoke": False, "water_leak": False,
        })
        message = "Tous les appareils réinitialisés"
    else:
        return jsonify(error="Action inconnue"), 400

    log(message, kind)
    if push:
        send_push(*push)
    return jsonify(state)


if __name__ == "__main__":
    if ACCESS_PASSWORD == "maison-demo":
        app.logger.warning("Mot de passe local de démonstration : maison-demo. Changez SMART_HOME_PASSWORD avant l'hébergement.")
    app.run(debug=False)
