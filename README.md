# RoomBook

Application web de réservation de salles, organisée en deux applications
indépendantes : API Django et interface React.

## Architecture

```text
backend/                 API Django REST Framework
  config/                Configuration Django, URLs et WSGI
  rooms/                 Salles, réservations, API, admin et tests
  startup.sh             Migration puis démarrage Gunicorn
frontend/                React + Vite, application SPA
  src/                   Routage, client API
  src/pages/             Pages : connexion/inscription, salles, réservation, mes réservations
  server.js              Serveur Node avec fallback vers index.html
```

Le backend ne sert pas l’interface React. La gestion des salles se fait dans
l’administration Django (`/admin/`). L’API utilise l’authentification par token.

## Versions détectées

| Outil | Versions installées | Utilisée par le projet |
| --- | --- | --- |
| Python (`py -0`) | 3.14.4 (par défaut), 3.12.10, 3.11.9 | **3.12.10** (`py -3.12`) |
| Node.js | 24.14.1 | 24.14.1 |
| npm | 11.11.0 | 11.11.0 |

Le lanceur `py` utilise Python 3.14 par défaut ; le backend est créé et testé
avec Python 3.12 (`py -3.12 -m venv .venv`), version prise en charge par
App Service Python. Choisissez la même version pour l’App Service.

## Lancement local — Windows PowerShell

### API Django

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:SECRET_KEY = (python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())")
$env:DEBUG = "true"
$env:ALLOWED_HOSTS = "localhost,127.0.0.1"
$env:CORS_ALLOWED_ORIGINS = "http://localhost:5173"
$env:CSRF_TRUSTED_ORIGINS = "http://localhost:5173"
$env:DATABASE_URL = "sqlite:///db.sqlite3"
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

L’API est disponible sur `http://localhost:8000`. Contrôle de santé :
`GET /api/health/`.

### Interface React

Dans un autre terminal :

```powershell
cd frontend
Copy-Item .env.example .env
npm install
npm run dev
```

Vite démarre sur `http://localhost:5173`. La variable `VITE_API_URL` est
intégrée à la compilation ; configurez-la avant `npm run build`.
Pour tester le serveur Node et le fallback SPA en local :

```powershell
npm run build
npm start
```

Le serveur Node écoute sur `http://localhost:8080` (ou sur le port donné par
`PORT`) et renvoie `index.html` pour les routes de l’application.

## Variables d’environnement

Les fichiers `backend/.env.example` et `frontend/.env.example` donnent des
exemples sans secret de production. Django ne charge pas automatiquement les
fichiers `.env` : fournissez les variables à l’environnement du processus.

### Backend

| Variable | Usage |
| --- | --- |
| `SECRET_KEY` | Clé secrète Django, obligatoire |
| `DEBUG` | `true` en local, `false` en production |
| `ALLOWED_HOSTS` | Hôtes Django, séparés par des virgules |
| `DATABASE_URL` | URL SQLite locale ou URL PostgreSQL de production |
| `CORS_ALLOWED_ORIGINS` | Origines du frontend, séparées par des virgules |
| `CSRF_TRUSTED_ORIGINS` | Origines de confiance Django, séparées par des virgules |

En production, configurez ces variables dans l’App Service Python. Le script
`backend/startup.sh` applique les migrations avant de lancer Gunicorn sur le
port 8000. Exécutez `python manage.py collectstatic --noinput` au déploiement ;
`whitenoise` sert alors les fichiers statiques de l’administration.

### Frontend

| Variable | Usage |
| --- | --- |
| `VITE_API_URL` | URL de base de l’API ; locale : `http://localhost:8000` |

Sur l’App Service Node.js, définissez `VITE_API_URL` pendant le build, exécutez
`npm run build`, puis démarrez avec `npm start`. Le serveur Node intégré fournit
le fallback SPA requis pour les routes côté client.

## API

- `GET /api/health/` — état du service
- `POST /api/auth/register/` — inscription et création d’un token
- `POST /api/auth/login/` — connexion et obtention d’un token
- `GET /api/rooms/` — liste des salles
- `GET|POST /api/reservations/` — liste personnelle et création
- `DELETE /api/reservations/{id}/` — annulation par le propriétaire

Les réservations refusent les fins antérieures ou égales au début et les
créneaux qui chevauchent une réservation existante dans la même salle.

## Routes du frontend

- `/login`, `/register` — connexion et inscription
- `/rooms` — liste des salles
- `/reserve` — formulaire de réservation (`?room=<id>` présélectionne une salle)
- `/reservations` — mes réservations, avec annulation

Les routes sont gérées côté client (`react-router-dom`) ; le serveur doit
renvoyer `index.html` pour toute route inconnue, ce que fait `server.js`.

## Tests

```powershell
cd backend
python manage.py test
```

```powershell
cd frontend
npm run build
```
