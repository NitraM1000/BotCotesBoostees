# Bot Cotes Boostées — Contexte projet

> Fichier de contexte pour agents IA et contributeurs. À lire en premier.
> Décrit l'intention, l'architecture cible et les conventions. Pas un journal de tâches.

## 1. Objectif

Un bot **Discord + Telegram** qui publie les **cotes boostées** (boosted odds /
"boosts") proposées par chaque bookmaker, agrégées et présentées de façon claire.

Le cœur du projet — et la seule partie réellement difficile — est la
**récupération fiable et pertinente des cotes boostées** sur des bookmakers
hétérogènes. Une fois les données récupérées dans un format normalisé, la
diffusion (bots, formatage, planification) est simple et secondaire.

### Principes directeurs
- **Le scraping varie complètement d'un bookmaker à l'autre.** Chaque bookmaker
  est un module isolé ("adaptateur") qui ne connaît que sa propre source.
- **Ajouter / retirer un bookmaker doit être trivial** : déposer un fichier
  adaptateur + l'activer dans la config. Aucun autre code à toucher.
- **Sortie normalisée** : tous les adaptateurs renvoient le même modèle de
  données, quelle que soit leur méthode de collecte.
- **MAJ ultra-simples** : `git pull` + redémarrage, idéalement sans toucher au
  reste du système.

## 2. Périmètre initial

- Bookmakers de départ : **Winamax**, **Betclic** (marché FR).
- Liste des bookmakers **modifiable très facilement** (registre + config).
- Méthode de collecte : **non figée**. Chaque adaptateur choisit la sienne
  (voir §5). Les premiers seront prototypés avant de trancher globalement.

## 3. Architecture cible

```
botcotesboostees/
├── core/
│   ├── models.py          # BoostedOdd, dataclass normalisée (voir §4)
│   ├── registry.py        # découverte/chargement des adaptateurs
│   ├── runner.py          # orchestre la collecte de tous les adaptateurs actifs
│   └── store.py           # cache / dédup / persistance légère (voir §6)
├── adapters/
│   ├── base.py            # classe abstraite BookmakerAdapter
│   ├── winamax.py
│   ├── betclic.py
│   └── ...                # 1 fichier = 1 bookmaker
├── publishers/
│   ├── discord_bot.py
│   └── telegram_bot.py
├── config/
│   └── bookmakers.yaml    # liste activée + paramètres par bookmaker
├── tests/
│   └── adapters/          # 1 jeu de fixtures par adaptateur
├── main.py                # point d'entrée local
└── CLAUDE.md
```

Séparation stricte en 3 couches : **collecte** (adapters) → **normalisation +
état** (core) → **diffusion** (publishers). Les couches ne communiquent que via
le modèle `BoostedOdd`. Un publisher ne sait jamais d'où vient une cote ; un
adaptateur ne sait jamais qu'il existe un bot Discord.

## 4. Contrat d'un adaptateur

Toute source implémente la même interface (à figer dans `adapters/base.py`) :

```python
class BookmakerAdapter(ABC):
    name: str          # "winamax"
    display_name: str  # "Winamax"

    @abstractmethod
    async def fetch(self) -> list[BoostedOdd]:
        """Retourne les cotes boostées courantes, normalisées."""
```

Modèle de sortie normalisé (esquisse, à affiner) :

```python
@dataclass
class BoostedOdd:
    bookmaker: str          # "winamax"
    event: str              # "PSG - OM"
    sport: str              # "football"
    market: str             # libellé du pari boosté
    selection: str          # la sélection précise
    odds_boosted: float
    odds_original: float | None
    boost_pct: float | None # calculé si possible
    url: str | None         # lien direct vers le boost
    starts_at: datetime | None
    fetched_at: datetime
    raw_id: str             # id stable côté bookmaker → dédup
```

**Règle d'or** : la complexité spécifique (auth, headers, parsing, JS) reste
**confinée dans l'adaptateur**. Le core ne doit jamais contenir de logique
propre à un bookmaker.

## 5. Méthodes de collecte (à trancher par adaptateur)

Décision non prise — documentée pour choisir au cas par cas :

1. **API non-officielle (endpoints JSON internes)** — reverse-engineering des
   requêtes XHR du site/app. *+ rapide, robuste, peu de données ; − peut casser
   si l'API change, parfois protégée.* À tenter en premier sur chaque bookmaker.
2. **Scraping HTML** — parsing de pages rendues serveur. *+ simple ; − fragile,
   souvent insuffisant sur sites très JS.*
3. **Headless browser (Playwright)** — rendu JS complet. *+ marche partout ;
   − lent, lourd, plus dur à déployer.* Filet de sécurité quand 1 et 2 échouent.

Méthodologie : pour chaque bookmaker, inspecter le trafic réseau pour repérer un
endpoint JSON de boosts → si trouvé, adaptateur API ; sinon fallback Playwright.

### Leçons de collecte (générales — valables pour TOUT bookmaker)

Acquises sur Winamax, à appliquer d'office aux suivants pour éviter de
repiquer les mêmes murs :

1. **WAF anti-bot fréquent.** Un `GET` direct (urllib/aiohttp/curl) renvoie
   souvent 403 même avec headers navigateur : le site exige un challenge JS
   (DataDome, Cloudflare…). Ne pas s'acharner en HTTP → passer Playwright.
2. **Sites = SPA.** Le HTML brut est une coquille vide ("Chargement…") ; les
   cotes sont injectées par le JS *après* chargement. Donc soit on trouve
   l'**endpoint JSON interne** (onglet Réseau du navigateur, filtrer XHR/fetch),
   soit on rend la page avec Playwright. Parser le HTML brut est en général
   inutile.
3. **Les données vivent souvent dans une variable JS globale** (Winamax :
   `window.PRELOADED_STATE`). Inspecter `window` dans la console pour la
   repérer. Sinon, capturer la réponse de l'endpoint XHR qui porte les cotes.
4. **Capturer du réel AVANT de coder le parser.** Toujours partir d'une capture
   réelle (state ou réponse JSON) → comprendre la structure exacte, ne jamais
   deviner les noms de champs. Sauver cette capture en fixture de test.
5. **Repérer le marqueur "boost".** Chaque bookmaker signale ses boosts
   différemment (Winamax : un *sport dédié* id 100000 ; ailleurs : un flag, une
   catégorie, une ancienne cote présente…). Isoler cette détection en un seul
   endroit dans l'adaptateur.
6. **Playwright : ne JAMAIS attendre `networkidle`** sur ces sites (live/polling
   → réseau jamais idle → faux timeout). Faire `wait_until="domcontentloaded"`
   puis `wait_for_function` sur la donnée voulue (ex. `window.PRELOADED_STATE`).
7. **Robustesse anti-WAF Playwright** : args furtifs
   (`--disable-blink-features=AutomationControlled`, UA réaliste, locale fr-FR)
   et, si le headless "froid" est bloqué, réutiliser un `storage_state`
   (cookies exportés d'un vrai navigateur ayant passé le challenge).
8. **Découpe collecte / parsing.** `fetch()` = réseau+navigateur (sale,
   non testable) ; `parse_*()` = fonction pure testable sur fixture, sans réseau.

> Note légale/conformité : vérifier les CGU de chaque bookmaker, respecter un
> rate-limiting raisonnable, prévoir un User-Agent et des délais. À garder en
> tête, pas un blocage à ce stade.

## 6. État & déduplication

- Les boosts apparaissent/disparaissent en continu. Le store doit détecter
  **nouveau / encore présent / disparu** via `(bookmaker, raw_id)`.
- Objectif : ne notifier que les **nouveaux** boosts, pas re-poster l'existant.
- Persistance légère suffit au départ (SQLite ou fichier JSON). Pas de DB lourde.

## 7. Déploiement & exploitation

- **Local** : `python main.py` après `pip install -r requirements.txt` (ou venv).
  Doit tourner sans config serveur.
- **Serveur** : AWS **Lightsail**. Process long-running (systemd) ou conteneur.
- **GitHub** : tout le code versionné, secrets hors repo (`.env`, jamais commit).
- **MAJ ultra-simples** : objectif `git pull` + restart. Prévoir un script
  (`update.sh`) et idéalement un déploiement reproductible (Docker à évaluer).
- Config via variables d'env / `.env` : tokens Discord & Telegram, paramètres.

## 8. État d'avancement

- [x] Définition du contexte et de l'architecture (ce fichier)
- [x] Squelette du projet (core + base adapter)
- [x] Store + dédup (JSON, `core/store.py`)
- [x] Adaptateur Winamax — parser validé sur capture réelle (voir note ci-dessous)
- [x] Winamax : collecte Playwright en réel ✅ (headless passe le WAF sans cookies,
      9 boosts récupérés en live le 2026-06-20)
- [ ] Adaptateur Betclic (prototype collecte)
- [x] Publishers Discord / Telegram ✅ (webhook Discord + Bot API Telegram, HTTP
      pur via aiohttp ; embeds riches ; boucle continue dans main.py ; amorçage
      silencieux au 1er run ; testé bout-en-bout sur capture réelle)
- [ ] Déploiement Lightsail + script MAJ

### Note diffusion (publishers)
- **Discord** : webhook (POST HTTP), pas de gateway ni discord.py. URL dans
  `DISCORD_WEBHOOK_URL`. Embeds riches, max 10/message (chunké).
- **Telegram** : Bot API `sendMessage` (parse_mode=HTML). `TELEGRAM_TOKEN` +
  `TELEGRAM_CHAT_ID`.
- Un publisher sans secret est simplement ignoré (mode console en dev).
- Mise en forme centralisée dans `publishers/format.py` (cohérence + 1 seul
  endroit à modifier). Boucle + amorçage silencieux : `main.py`. Intervalle :
  `POLL_INTERVAL` (défaut 300 s).

### Note collecte Winamax (acquis du prototypage)
- SPA + WAF anti-bot (403 en HTTP direct) → collecte via **Playwright** headless,
  qui lit `window.PRELOADED_STATE`.
- Les boosts sont un **sport dédié** : `sportId == 100000` ("Cotes boostées"),
  page `…/sports/100000`.
- Cotes = décimales directes dans `odds[outcomeId]`. Ancienne cote dans
  `bets[betId].previousOdd` (→ `boost_pct`). Libellé marché : `bets.betTitle`.
- Parser pur `parse_preloaded_state()` testé sur fixture réelle
  (`tests/adapters/fixtures/winamax_boosts.json`).

## 9. Conventions

- Python, async (`asyncio`) pour la collecte concurrente des adaptateurs.
- Un adaptateur ne lève jamais d'exception au runner : il logge et renvoie `[]`
  en cas d'échec, pour qu'un bookmaker cassé n'arrête pas les autres.
- Tests d'adaptateur basés sur des **fixtures** (réponses réelles capturées),
  jamais d'appel réseau en test.
- Priorité absolue à chaque étape : **qualité et pertinence des cotes
  récupérées** avant toute fonctionnalité de confort.
