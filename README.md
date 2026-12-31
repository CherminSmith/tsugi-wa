<img src="web/public/logo.svg" height="64" alt="次は？">

# Tsugi wa?

*次は？ (tsugi wa?) is Japanese for "what's next?"*

**What anime should I watch next?** Type your MyAnimeList or AniList username and get
recommendations from your own list, each one with the reason behind it.

### [▶ Try it live](https://tsugi-wa-276096096992.europe-west1.run.app)

*No account needed, your list only has to be public. The server sleeps when nobody visits it, so
the first search can take about 15 seconds. No list at hand? Choose "From one anime".*

<p>
  <img src="docs/discover.jpg" width="300" alt="Recommendations for a user, with the reason for each one">
  <img src="docs/details.jpg" width="300" alt="Details of an anime: score, genres and synopsis">
</p>

## What it does

| Section | What you get |
|---|---|
| **Discover** | Stories that aren't on your list yet |
| **Continue** | The next season or movie of what you liked |
| **Planned** | Where to start with your plan to watch |
| **New** | New stories from the last two seasons |
| **From one anime** | "If you liked this, watch that", without a list |

## Does it work?

I compared every idea with a simple one: recommending what is popular.

**Hiding part of each list and trying to guess it** (50,000 users).
Precision@10 is the share of our 10 recommendations that were in the hidden part:

| Model | Precision@10 | Different anime recommended |
|---|---|---|
| Popularity | 0.142 | 0.65% of the catalogue |
| Item-item, cosine similarity | **0.238** | 13.3% |

Many of those hits were second seasons, which are easy to guess. So I made the test harder: **only
stories that are new for the user** (about 5,000 users who were not used to tune anything):

| Model | Precision@10 | Different anime recommended |
|---|---|---|
| Item-item, cosine similarity | 0.150 | 9.9% |
| **EASE** (the one in the app) | **0.222** | **16.9%** |

**A blind test with two anime experts.** They scored recommendations from 0 ("not interested") to
2 ("I would watch it") without knowing where each one came from:

| Source | Mean score |
|---|---|
| Popular anime | 0.83 |
| Previous version (cosine) | 1.25 |
| **Current version (EASE)** | **1.42** |

It is a small test (12 anime per source), a sanity check and not a proof.

## How it works

```mermaid
flowchart LR
  A[Your public list] --> B[EASE<br>31M positive ratings]
  A --> C[Fan votes<br>anime since 2021]
  B --> D[Rules about sagas]
  C --> D
  D --> E[Recommendations<br>with their reason]
```

- **EASE**, a linear model that learns which anime predict which others. It was trained on 31
  million positive ratings (8 or more) from 280,000 users.
- **Anime since 2021** aren't in that dataset, so the model has never seen them. They are ranked
  with what MyAnimeList users recommend to fans of each anime, plus popularity and score.
- **Rules about sagas.** A good model still says silly things, like recommending season 3 of
  something you haven't started. A graph of prequels and sequels makes sure that you start at the
  beginning, get one entry per saga and never go backwards.
- **Reasons.** Each card says which anime from your list led to it. If there is no solid reason, it
  doesn't make one up.

## What I learned

- **Measure the right thing.** The first metric looked great because it rewarded obvious sequels.
- **Don't tune on the test set.** Parameters were chosen with one group of users and checked with
  another.
- **Numbers aren't enough.** Many problems only showed up when real fans looked at the results.
- **Half precision is enough.** Storing the models in float16 halves their size, and in the lists I
  checked the recommendations didn't change.

## Built with

**Model and data:** Python, NumPy, pandas, SciPy, scikit-learn ·
**API:** FastAPI ·
**Web:** React, TypeScript, Vite ·
**Deployment:** Docker, Google Cloud Run

```
notebooks/                  The whole story, from exploring the API to the final model
src/mal_anime_recommender/  Models, saga rules, reasons and API clients
api.py                      The API, which also serves the web
web/                        The web
scripts/                    Download data and update the catalogue
deploy/                     Publish in Cloud Run, with a cap on the bill
```

## Run it

The trained models and the data are not in the repository because of their size, so a fresh clone
won't start until you create them:

1. Get a [MyAnimeList API key](https://myanimelist.net/apiconfig) and save it in
   `.streamlit/secrets.toml` as `MAL_CLIENT_ID = "..."`.
2. Download the
   [Anime Recommendation Database 2020](https://www.kaggle.com/datasets/hernan4444/anime-recommendation-database-2020)
   to `data/raw/`.
3. Follow the notebooks in order. They create the `artifacts/` folder.

With the models ready, you need [uv](https://docs.astral.sh/uv/) and Node:

```bash
npm ci --prefix web
npm run build --prefix web
uv run fastapi run api.py
```

Then open http://localhost:8000. To add the anime of a new season:
`uv run python scripts/update_new_anime.py`.

## Privacy and credits

Lists are read when you ask and never stored
([privacy](https://tsugi-wa-276096096992.europe-west1.run.app/privacy.html)).

This is a personal, non-commercial project. Covers, synopses and scores come from the official
[MyAnimeList](https://myanimelist.net) and [AniList](https://anilist.co) APIs and belong to their
owners. It is not affiliated with or endorsed by either of them. If you want something removed,
please open an issue.
