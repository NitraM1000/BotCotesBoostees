# Bot Cotes Boostées

Bot **Discord + Telegram** qui publie les **cotes boostées** des bookmakers,
agrégées et normalisées. Architecture par adaptateurs : ajouter un bookmaker =
déposer un fichier + l'activer en config.

> Contexte technique détaillé (archi, conventions, leçons de collecte) :
> voir [`CLAUDE.md`](CLAUDE.md).

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium     # serveur : --with-deps (root)
```

## Configuration

```bash
cp .env.example .env      # puis remplir les secrets (jamais commité)
```

- **Discord** : un salon par bookmaker → un webhook → `DISCORD_WEBHOOK_<BOOKMAKER>`.
- **Telegram** : token `@BotFather` (`TELEGRAM_TOKEN`) + `TELEGRAM_CHAT_ID`.
- Bookmakers actifs : `config/bookmakers.yaml`.

## Lancer

```bash
python main.py                      # boucle continue (collecte + diffusion)
python scripts/run_winamax_live.py  # collecte Winamax seule (debug)
python scripts/test_publish.py      # test diffusion immédiate (setup)
```

## Tests

```bash
PYTHONPATH=. python -m pytest        # parsers testés sur fixtures réelles
```

## Mise à jour (serveur)

```bash
git pull && sudo systemctl restart botcotes   # cf. CLAUDE.md §7
```
