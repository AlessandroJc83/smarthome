# SmartHome

Tableau de bord web en français pour piloter une maison depuis un navigateur. Les appareils actuellement présents sont des **simulations** : aucune ampoule, chaudière, alarme ou sonde physique n'est encore reliée.

## Utiliser le site

Le serveur se lance une fois sur une machine ou un hébergement. Les autres ordinateurs et le téléphone ouvrent ensuite simplement l'adresse du site dans leur navigateur ; ils n'installent pas de programme.

Pour lancer la démo sur cet ordinateur :

```powershell
python -m pip install -r requirements.txt
$env:SMART_HOME_PASSWORD="choisir-un-mot-de-passe"
$env:FLASK_SECRET_KEY="une-cle-aleatoire-longue-et-secrete"
python app.py
```

Ouvre ensuite `http://127.0.0.1:5000`. Le mot de passe de démonstration `maison-demo` est utilisé si `SMART_HOME_PASSWORD` n'est pas défini. Il faut impérativement le remplacer avant de rendre le site public.

## Héberger le site

Le dépôt contient `render.yaml` pour créer un service web Python sur Render. Dans Render, crée un nouveau service Blueprint depuis le dépôt GitHub, puis définis `SMART_HOME_PASSWORD` avec un mot de passe personnel. Le site obtenu est accessible en HTTPS depuis les autres appareils. GitHub Pages seul ne suffit pas : cette application a besoin du serveur Flask pour conserver l'état et émettre les notifications push. Le stockage local des services Render gratuits est temporaire : après un redémarrage ou un déploiement, les abonnements push enregistrés dans le fichier local peuvent être perdus. Pour un usage fiable, prévoir un stockage persistant (disque ou base de données).

## Notifications push sur le téléphone

Les push Web nécessitent une adresse HTTPS, les clés VAPID, et l'autorisation de notification accordée sur le téléphone. À la racine du dépôt, génère les clés :

```powershell
python -m pip install -r requirements.txt
python generer_cles_vapid.py
```

Dans les réglages du service Render, renseigne `VAPID_PUBLIC_KEY` avec le contenu de `vapid_public_key.txt`, et `VAPID_SUBJECT` avec une adresse de contact (par exemple `mailto:toi@example.com`). Ajoute `vapid_private.pem` comme **Secret File** nommé `/etc/secrets/vapid_private.pem`, puis définis `VAPID_PRIVATE_KEY_FILE=/etc/secrets/vapid_private.pem`. Ne publie jamais la clé privée dans GitHub. Redéploie le service, ouvre son adresse HTTPS sur le téléphone et appuie sur **Notifications téléphone**. Autorise ensuite les notifications. Sur iPhone, ouvre le site avec Safari et ajoute-le à l'écran d'accueil avant d'activer les notifications.

Pour vérifier le push, active l'alarme dans le tableau de bord, puis utilise **Simuler une intrusion**. Une intrusion simulée quand l'alarme est désactivée ne pousse pas de notification.

## Limites actuelles

- Les commandes de lumières, température, volets et sécurité modifient un état de démonstration en mémoire. Un redémarrage remet les valeurs à zéro.
- Le push est un vrai push navigateur quand le serveur, HTTPS et les clés VAPID sont configurés. Il signale les intrusions simulées quand l'alarme est active.
- Pour piloter les appareils physiques, il faudra relier leurs équipements à une plateforme domotique (par exemple Home Assistant) et préciser les marques/protocoles des équipements. Le tableau de bord ne remplace pas un système d'alarme certifié.
