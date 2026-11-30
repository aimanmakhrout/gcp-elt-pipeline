# gcp-elt-pipeline

Pipeline ELT quotidien qui collecte la météo horaire de 7 villes marocaines et la charge dans BigQuery.
Les données sont nettoyées en SQL (architecture médaillon) puis visualisées dans Looker Studio.

Projet de fin d'études (PFE) en Data Engineering.

---

## Sommaire

1. [Architecture](#architecture)
2. [Stack technique](#stack-technique)
3. [Structure du dépôt](#structure-du-dépôt)
4. [Installation et exécution locale](#installation-et-exécution-locale)
5. [Exécution avec Docker](#exécution-avec-docker)
6. [Automatisation avec GitHub Actions](#automatisation-avec-github-actions)
7. [Modèle de données](#modèle-de-données)
8. [Idempotence](#idempotence)
9. [Choix techniques et limites de la Sandbox](#choix-techniques-et-limites-de-la-sandbox)
10. [Passage en production](#passage-en-production)
11. [Dashboard](#dashboard)
12. [Auteur](#auteur)

---

## Architecture

Villes couvertes : Casablanca, Rabat, Settat, Marrakech, Tanger, Fes, Agadir.

```mermaid
flowchart LR
    API["API Open-Meteo<br/>(sans clé)"]

    subgraph Python["src/main.py (orchestration)"]
        E["extract.py<br/>requests + retries"]
        L["load.py<br/>aplatissement JSON"]
        T["transform.py<br/>exécute sql/*.sql"]
    end

    RAW[("data/raw/date=YYYY-MM-DD/<br/>ville.json")]

    subgraph BQ["BigQuery"]
        B["Bronze<br/>raw_weather.raw_weather_tab"]
        S["Silver<br/>clean_weather.weather_hourly"]
        G["Gold<br/>clean_weather.weather_daily"]
    end

    LS["Looker Studio<br/>dashboard"]
    GHA["GitHub Actions<br/>cron 06:00 UTC"]

    API --> E --> RAW --> L
    L -->|"load job<br/>WRITE_APPEND"| B
    B -->|"01_hourly.sql<br/>déduplication"| S
    S -->|"02_daily.sql<br/>agrégation"| G
    G --> LS
    T -.-> S
    T -.-> G
    GHA -.->|"Workload Identity<br/>Federation"| Python
```

Le flux est le suivant :

1. **Extract** : appel à l'API Open-Meteo pour chaque ville. Le JSON brut est sauvegardé en local.
2. **Load** : le JSON est aplati (1 ligne = 1 ville + 1 heure). Les lignes sont chargées dans la table Bronze.
3. **Transform** : deux requêtes SQL construisent la couche Silver (horaire, dédupliquée) puis la couche Gold (journalière, agrégée).

---

## Stack technique

| Domaine | Outil |
|---|---|
| Langage | Python 3.12 |
| Source de données | API Open-Meteo (gratuite, sans clé) |
| Appels HTTP | `requests` |
| Entrepôt de données | Google BigQuery (Sandbox) |
| Client BigQuery | `google-cloud-bigquery` |
| Transformations | SQL BigQuery (architecture médaillon) |
| Conteneur | Docker (`python:3.12-slim`, utilisateur non-root) |
| Orchestration planifiée | GitHub Actions (cron quotidien) |
| Authentification | Service Account + impersonation (local) / Workload Identity Federation (CI) |
| Visualisation | Looker Studio |

---

## Structure du dépôt

```text
gcp-elt-pipeline/
├── .github/
│   └── workflows/
│       └── daily.yml          # Exécution quotidienne + lancement manuel
├── data/
│   └── raw/
│       └── date=YYYY-MM-DD/   # JSON bruts par ville (non versionnés)
├── sql/
│   ├── 01_hourly.sql          # Bronze -> Silver (déduplication, typage)
│   └── 02_daily.sql           # Silver -> Gold (agrégats journaliers)
├── src/
│   ├── __init__.py
│   ├── config.py              # Lecture de la configuration (.env)
│   ├── extract.py             # Appels API + sauvegarde du JSON brut
│   ├── load.py                # Aplatissement + load job BigQuery
│   ├── transform.py           # Exécution des fichiers SQL
│   └── main.py                # Orchestration extract -> load -> transform
├── .env.example               # Modèle des variables d'environnement
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## Installation et exécution locale

### Prérequis

- Python 3.12
- Google Cloud CLI (`gcloud`)
- Un projet GCP avec BigQuery activé
- Le droit d'impersoner le Service Account `elt-pipeline-sa` (rôle `Service Account Token Creator`)

### 1. Cloner le dépôt et créer l'environnement virtuel

```powershell
git clone https://github.com/<votre-compte>/gcp-elt-pipeline.git
cd gcp-elt-pipeline

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configurer les variables d'environnement

```powershell
Copy-Item .env.example .env
notepad .env
```

Renseignez les valeurs demandées dans `.env.example` (identifiant du projet GCP, localisation BigQuery, etc.).
Le fichier `.env` n'est jamais versionné.

### 3. S'authentifier sans clé JSON

Le projet n'utilise aucune clé de Service Account.
En local, vos identifiants personnels servent à emprunter l'identité du Service Account :

```powershell
gcloud auth application-default login `
  --impersonate-service-account=elt-pipeline-sa@gcp-elt-pipeline-516018.iam.gserviceaccount.com
```

Les bibliothèques Google utilisent ensuite automatiquement ces identifiants (Application Default Credentials).

### 4. Lancer le pipeline

Exécution pour la veille (journée complète de 24 heures, valeur par défaut) :

```powershell
python -m src.main
```

Exécution pour une date passée (backfill) :

```powershell
python -m src.main --date 2026-11-25
```

---

## Exécution avec Docker

L'image est basée sur `python:3.12-slim` et s'exécute avec un utilisateur non-root.

### Construire l'image

```powershell
docker build -t gcp-elt-pipeline .
```

### Lancer le conteneur

Le fichier d'identifiants créé par `gcloud auth application-default login` est monté en lecture seule.
Aucune clé n'est copiée dans l'image.

```powershell
docker run --rm `
  --env-file .env `
  -v "$env:APPDATA\gcloud\application_default_credentials.json:/creds/adc.json:ro" `
  -e GOOGLE_APPLICATION_CREDENTIALS=/creds/adc.json `
  gcp-elt-pipeline
```

Backfill avec Docker :

```powershell
docker run --rm `
  --env-file .env `
  -v "$env:APPDATA\gcloud\application_default_credentials.json:/creds/adc.json:ro" `
  -e GOOGLE_APPLICATION_CREDENTIALS=/creds/adc.json `
  gcp-elt-pipeline --date 2026-11-25
```

---

## Automatisation avec GitHub Actions

Le workflow `.github/workflows/daily.yml` lance le pipeline :

- chaque jour à **06:00 UTC** (`cron: "0 6 * * *"`) ;
- manuellement depuis l'onglet **Actions** (`workflow_dispatch`).

### Authentification : Workload Identity Federation

La politique de l'organisation GCP bloque la création de clés JSON.
GitHub Actions s'authentifie donc avec **Workload Identity Federation** :

1. GitHub émet un jeton OIDC pour l'exécution du workflow.
2. Google Cloud vérifie ce jeton grâce à un *Workload Identity Pool*.
3. Le workflow reçoit des identifiants temporaires du Service Account `elt-pipeline-sa`.

Aucun secret de longue durée n'est stocké dans GitHub.

### Mise en place (une seule fois)

```powershell
$PROJECT_ID = "gcp-elt-pipeline-516018"
$PROJECT_NUMBER = gcloud projects describe $PROJECT_ID --format="value(projectNumber)"
$REPO = "<votre-compte>/gcp-elt-pipeline"
$SA = "elt-pipeline-sa@$PROJECT_ID.iam.gserviceaccount.com"

gcloud iam workload-identity-pools create "github-pool" `
  --project=$PROJECT_ID --location="global" `
  --display-name="GitHub Actions"

gcloud iam workload-identity-pools providers create-oidc "github-provider" `
  --project=$PROJECT_ID --location="global" `
  --workload-identity-pool="github-pool" `
  --issuer-uri="https://token.actions.githubusercontent.com" `
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" `
  --attribute-condition="assertion.repository=='$REPO'"

gcloud iam service-accounts add-iam-policy-binding $SA `
  --project=$PROJECT_ID `
  --role="roles/iam.workloadIdentityUser" `
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github-pool/attribute.repository/$REPO"
```

### Extrait du workflow

```yaml
permissions:
  contents: read
  id-token: write   # nécessaire pour obtenir le jeton OIDC

steps:
  - uses: actions/checkout@v4

  - uses: google-github-actions/auth@v2
    with:
      workload_identity_provider: projects/<PROJECT_NUMBER>/locations/global/workloadIdentityPools/github-pool/providers/github-provider
      service_account: elt-pipeline-sa@gcp-elt-pipeline-516018.iam.gserviceaccount.com
```

### Principe du moindre privilège

Le Service Account `elt-pipeline-sa` a seulement deux rôles :

| Rôle | Usage |
|---|---|
| `BigQuery Data Editor` | Créer et écrire les tables |
| `BigQuery Job User` | Lancer les load jobs et les requêtes |

---

## Modèle de données

Le modèle suit l'architecture **médaillon** (Bronze, Silver, Gold).

| Couche | Table | Grain | Construction |
|---|---|---|---|
| Bronze | `raw_weather.raw_weather_tab` | 1 ligne par ville, heure et chargement | Load job `WRITE_APPEND`, partition par `extract_date` |
| Silver | `clean_weather.weather_hourly` | 1 ligne par ville et par heure | `sql/01_hourly.sql` |
| Gold | `clean_weather.weather_daily` | 1 ligne par ville et par jour | `sql/02_daily.sql` |

### Bronze : `raw_weather.raw_weather_tab`

- Données brutes aplaties depuis le JSON : 7 villes x 24 heures = **168 lignes par jour**.
- Contient l'horodatage d'ingestion `ingested_at`.
- Peut contenir des doublons si une même date est rechargée. C'est voulu : la déduplication se fait en Silver.

### Silver : `clean_weather.weather_hourly`

- Déduplication avec :
  ```sql
  ROW_NUMBER() OVER (PARTITION BY city, time ORDER BY ingested_at DESC)
  ```
  Seule la version la plus récente de chaque couple (ville, heure) est conservée.
- Conversion de `time` de `STRING` vers `DATETIME`.

### Gold : `clean_weather.weather_daily`

Agrégats journaliers par ville, utilisés par le dashboard.

| Colonne | Description |
|---|---|
| `city` | Ville |
| `obs_date` | Date d'observation |
| `temp_avg` | Température moyenne (AVG) |
| `temp_min` | Température minimale (MIN) |
| `temp_max` | Température maximale (MAX) |
| `humidity_avg` | Humidité moyenne (AVG) |
| `precipitation_total` | Précipitations cumulées (SUM) |
| `wind_max` | Vent maximal (MAX) |
| `hours_count` | Nombre d'heures agrégées (contrôle qualité, 24 attendu) |

Les tables Silver et Gold sont créées avec `CREATE OR REPLACE TABLE`, **partitionnées par `obs_date`** et **clusterisées par `city`**.

---

## Idempotence

Relancer le pipeline pour une même date donne le même résultat final.

| Étape | Mécanisme |
|---|---|
| Extract | Le fichier `data/raw/date=YYYY-MM-DD/<ville>.json` est écrasé à chaque exécution. |
| Load | Les lignes sont ajoutées (`WRITE_APPEND`). Un rechargement crée des doublons en Bronze, avec un `ingested_at` plus récent. |
| Transform (Silver) | `ROW_NUMBER()` garde une seule ligne par (ville, heure) : la plus récente. |
| Transform (Gold) | La table est entièrement recalculée depuis Silver avec `CREATE OR REPLACE TABLE`. |

Le backfill (`--date`) suit exactement le même chemin. Il est donc sans risque.

### Robustesse de l'extraction

- Timeout de **10 secondes** par requête.
- **3 tentatives** avec backoff exponentiel, uniquement sur les erreurs **5xx** et les erreurs réseau.
- Arrêt immédiat sur une erreur **4xx** : une requête invalide ne réussira pas en réessayant.

---

## Choix techniques et limites de la Sandbox

Le projet tourne sur **BigQuery Sandbox** (sans facturation). Cela impose plusieurs contraintes.

| Limite de la Sandbox | Conséquence | Solution retenue |
|---|---|---|
| Pas de DML (`INSERT`, `UPDATE`, `DELETE`, `MERGE`) | Impossible de faire un upsert incrémental | Load jobs en `WRITE_APPEND` + tables reconstruites avec `CREATE OR REPLACE TABLE` (DDL autorisé) |
| Pas d'insertion en streaming | Pas d'ingestion ligne par ligne | Load jobs par lot, un par exécution |
| Expiration des tables et partitions après 60 jours | L'historique est limité à 60 jours | Acceptable pour un projet de démonstration |

Autres choix :

- **ELT plutôt qu'ETL** : les données brutes sont stockées telles quelles. Les transformations se font en SQL dans BigQuery. On peut ainsi recalculer Silver et Gold à tout moment.
- **Partitionnement et clustering** : les requêtes du dashboard filtrent par date et par ville. Elles lisent donc moins de données.
- **Aucune clé JSON** : impersonation en local et Workload Identity Federation en CI. Il n'y a aucun secret à faire tourner ou à protéger.

---

## Passage en production

Avec un compte facturé, l'architecture évoluerait ainsi :

| Aujourd'hui | En production |
|---|---|
| GitHub Actions (cron) | **Cloud Scheduler** qui déclenche un **Cloud Run Job** (même image Docker) |
| JSON brut sur le disque local / runner | JSON brut dans **Cloud Storage** (`gs://<bucket>/raw/date=YYYY-MM-DD/`) |
| `WRITE_APPEND` + reconstruction complète | **`MERGE` incrémental** sur la date traitée seulement |
| Expiration après 60 jours | Historique complet, règles de cycle de vie GCS pour le raw |

Améliorations complémentaires :

- Alertes en cas d'échec (Cloud Monitoring).
- Tests de qualité des données (par exemple `hours_count = 24`, absence de valeurs nulles).
- Transformations gérées avec dbt.

---

## Dashboard

Le rapport Looker Studio est construit sur `clean_weather.weather_daily`. Il contient :

- une courbe de `temp_avg` par jour, avec une ligne par ville ;
- un graphique en barres de `temp_max` par ville (tri décroissant) ;
- un tableau détaillé (ville, date, températures minimale et maximale, précipitations) ;
- une liste déroulante pour filtrer par ville.

Lien : disponible sur demande.

---

## Auteur

**Aiman Makhrout**
Projet de fin d'études en Data Engineering.

- GitHub : [aimanmakhrout](https://github.com/aimanmakhrout)
