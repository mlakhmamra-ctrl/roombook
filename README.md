# RoomBook

SaaS de réservation de salles pour les écoles, coworkings et PME, réalisé par
l’**Équipe Créneau** pour le Cloud Startup Challenge.

Chaque organisation cliente s’inscrit, ajoute ses salles et ses collègues, puis
chacun réserve ses créneaux. Les doubles réservations sont refusées, et les
administrateurs suivent l’occupation dans un tableau de bord.

| Rôle | Membre |
| --- | --- |
| Responsable produit | |
| Architecte Cloud | |
| Développeur(s) | |
| Responsable déploiement, sécurité et coûts | |

Auteurs : MOUSSAOUI Ismail, LEKHMAMRA Manal, AIT BOUCHOAR Fatima Ezzahra.

## Architecture

```text
Utilisateur ──HTTPS──► Frontend React (App Service, Node 24)
                            │ HTTPS + JWT
                            ▼
                   API Management (Consumption)   /api/identity · /api/rooms · /api/reservations
              ┌─────────────┼──────────────────┐
              ▼             ▼                  ▼
          Identité        Salles ◄──REST── Réservations        App Service B1 (PaaS), Python 3.12
              │             │                  │      └──message JSON──► file Azure Storage
              └───── VNet ──┴────── SSL ───────┘                              │ trigger
                            ▼                                                 ▼
          VM Ubuntu + PostgreSQL 16 (IaaS)                  Azure Function (FaaS, Flex Consumption)
          identity_db · rooms_db · reservations_db          audit (Table) · fichier .ics (Blob)
                                                            rapport quotidien (Blob, timer 06:00 UTC)
```

| Composant | Dossier | Responsabilité | Données |
| --- | --- | --- | --- |
| Identité | [services/identity](services/identity) | Organisations, comptes, rôles admin/membre ; émet des JWT signés RS256 | `identity_db` : utilisateurs, organisations, adhésions |
| Salles | [services/rooms](services/rooms) | Catalogue de salles par organisation ; écriture réservée aux admins ; limite du plan Starter | `rooms_db` : salles |
| Réservations | [services/reservations](services/reservations) | Créneaux, refus des chevauchements, annulation, tableau de bord ; publie les événements | `reservations_db` : réservations |
| Notifications | [functions/notifications](functions/notifications) | Audit de chaque événement, fichier calendrier `.ics`, rapport quotidien | Table `audit`, conteneurs `confirmations` et `reports` |
| Frontend | [frontend](frontend) | Application React (SPA) | aucune |
| Infrastructure | [infra](infra) | Script de déploiement Azure, cloud-init de la VM, politique API Management | — |

### Communication entre services

- **Synchrone (REST)** : Réservations appelle `GET /api/rooms/<id>/` du service
  Salles en transmettant le JWT de l’utilisateur. Le délai d’attente est de 5 s,
  avec 3 essais et un délai croissant. Une salle d’une autre organisation renvoie
  404, et un service indisponible donne une erreur 503 claire.
- **Asynchrone (événements)** : après chaque création ou annulation,
  Réservations dépose un message JSON (`reservation.created` /
  `reservation.cancelled`) dans la file `reservation-events`. La Function le
  traite. En cas d’échec, le message est retenté 5 fois, puis placé dans
  `reservation-events-poison`.
- **Authentification entre services** : le service Identité signe les JWT avec
  sa clé privée. Salles et Réservations les vérifient avec la clé publique seule,
  sans base partagée. Le jeton contient l’organisation, le rôle et le plan.

### API (via la gateway)

| Méthode | Chemin | Accès |
| --- | --- | --- |
| POST | `/api/identity/auth/register/` | public : crée l’organisation et son admin |
| POST | `/api/identity/auth/login/` | public |
| GET | `/api/identity/auth/me/` | connecté |
| GET, POST | `/api/identity/users/` | admin |
| GET | `/api/rooms/rooms/` | connecté (salles de son organisation) |
| POST, PATCH, DELETE | `/api/rooms/rooms/<id>/` | admin |
| GET, POST | `/api/reservations/reservations/` | connecté ; `?scope=organization` pour les admins |
| DELETE | `/api/reservations/reservations/<id>/` | propriétaire ou admin |
| GET | `/api/reservations/dashboard/` | connecté |
| GET | `/api/<service>/health/` | public |

## Lancement local (Windows PowerShell)

Prérequis : Python 3.12 (`py -3.12`) et Node.js 24.

```powershell
cd C:\Users\PC\OneDrive\Desktop\RoomBook
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r services\identity\requirements.txt -r services\rooms\requirements.txt -r services\reservations\requirements.txt
```

Générez une paire de clés JWT pour le développement, puis exportez les
variables communes **dans chaque terminal** de service :

```powershell
$keys = .\.venv\Scripts\python.exe infra\generate_jwt_keys.py | ConvertFrom-Json
$env:SECRET_KEY = "dev-local-only"; $env:DEBUG = "true"
$env:JWT_PRIVATE_KEY = $keys.private; $env:JWT_PUBLIC_KEY = $keys.public
```

Puis, un terminal par service :

```powershell
cd services\identity;     ..\..\.venv\Scripts\python.exe manage.py migrate; ..\..\.venv\Scripts\python.exe manage.py runserver 8101
cd services\rooms;        ..\..\.venv\Scripts\python.exe manage.py migrate; ..\..\.venv\Scripts\python.exe manage.py runserver 8102
cd services\reservations; ..\..\.venv\Scripts\python.exe manage.py migrate; ..\..\.venv\Scripts\python.exe manage.py runserver 8103
```

Et le frontend :

```powershell
cd frontend
npm install
npm run dev
```

Ouvrez http://localhost:5180. En local, Vite joue le rôle de la gateway : il
redirige `/api/<service>/…` vers le port du service. Sans file de messages
configurée, Réservations écrit les événements dans ses logs au lieu de les
envoyer.

Les ports 8101–8103 et 5180 évitent les ports courants (8000–8003, 5173),
souvent déjà pris par d’autres outils.

## Tests

```powershell
cd services\identity;     $env:SECRET_KEY="x"; ..\..\.venv\Scripts\python.exe manage.py test
cd services\rooms;        $env:SECRET_KEY="x"; ..\..\.venv\Scripts\python.exe manage.py test
cd services\reservations; $env:SECRET_KEY="x"; ..\..\.venv\Scripts\python.exe manage.py test
cd functions\notifications; ..\..\.venv\Scripts\python.exe -m unittest discover -s tests -t .
cd frontend; npm run build
```

## Variables d’environnement

Chaque service a son propre `.env.example`. En production, toutes les valeurs
sont des paramètres d’application App Service : aucun secret n’est dans le
dépôt.

| Variable | Services | Rôle |
| --- | --- | --- |
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` | 3 services | Configuration Django |
| `DATABASE_URL` | 3 services | Base PostgreSQL propre au service, `sslmode=require` |
| `CORS_ALLOWED_ORIGINS` | 3 services | Origine du frontend |
| `JWT_PRIVATE_KEY` | identité | Signe les jetons (PEM, sauts de ligne en `\n`) |
| `JWT_PUBLIC_KEY` | salles, réservations | Vérifie les jetons |
| `STARTER_ROOM_LIMIT` | salles | Nombre de salles du plan Starter (5) |
| `ROOMS_SERVICE_URL`, `ROOMS_SERVICE_TIMEOUT`, `ROOMS_SERVICE_RETRIES` | réservations | Appel REST au service Salles |
| `EVENTS_CONNECTION_STRING`, `EVENTS_QUEUE_NAME` | réservations | File d’événements |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | 3 services | Traces et logs vers Application Insights |
| `STORAGE_CONNECTION`, `EVENTS_QUEUE_NAME` | Function | File, Blob et Table |
| `VITE_API_URL` | frontend (build) | URL de la gateway API Management |

## Déploiement Azure

[infra/deploy-azure.ps1](infra/deploy-azure.ps1) crée toutes les ressources, en région **swedencentral**,
dans `rg-roombook-saas` et configure GitHub (secrets et variables). Il peut être
relancé : les ressources existantes sont conservées et les secrets renouvelés.

```powershell
powershell -ExecutionPolicy Bypass -File infra\deploy-azure.ps1
```

| Ressource | SKU | Rôle |
| --- | --- | --- |
| VM Ubuntu 24.04 + PostgreSQL 16 | Standard_B2ats_v2 (2 vCPU, 1 Go), SSD 30 Go | 3 bases ; port 5432 ouvert au seul sous-réseau des apps, SSH limité à l’IP de l’admin |
| Plan App Service Linux + 4 Web Apps | B1 | identity, rooms, reservations, web ; intégration VNet pour joindre la base |
| Function App | Flex Consumption, Python 3.12 | Notifications |
| API Management | Consumption | Gateway et CORS |
| Compte de stockage | Standard_LRS | File, Blob et Table |
| Log Analytics + Application Insights | paiement à l’usage | Journaux, traces, alertes |

### CI/CD

Un workflow par composant dans [.github/workflows](.github/workflows). Chacun se
déclenche uniquement quand son dossier change. Pour les services : vérification
Django, contrôle des migrations et tests, puis déploiement seulement si les tests
passent.

### Logs

```powershell
az webapp log tail -g rg-roombook-saas -n <nom de la Web App>
az vm run-command invoke -g rg-roombook-saas -n vm-roombook-db --command-id RunShellScript --scripts "journalctl -u postgresql --since '1 hour ago' | tail -50"
```

Application Insights rassemble les requêtes, les appels entre services, les
exécutions de la Function et les logs d’audit (connexions, créations de comptes
et de salles).

### Tout supprimer

```powershell
az group delete -n rg-roombook-saas --yes --no-wait
```
