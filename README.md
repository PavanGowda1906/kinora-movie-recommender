# Kinora: AI-Powered Movie Recommendation System

Kinora is a hybrid movie recommender with a fast, mobile-first web app, covering Hollywood classics and current Hindi, Kannada, Telugu, Tamil and Malayalam cinema. It combines **content-based filtering** (TF-IDF + cosine similarity) with **collaborative filtering** (user-based, item-based and SVD matrix factorisation) in a **weighted hybrid**, `score = α · content + (1 − α) · collaborative`. Each method is evaluated with RMSE, MAE, Precision@K, Recall@K and F1.

```
 MovieLens ──► preprocessing ──► TF-IDF features ─► Content kNN ─┐
 (100k ratings,   (clean titles,     user–item     ─► Item CF     │  α tuned on
  9.7k movies,     genres, tags,     residual       ─► User CF     ├─► validation ─► Hybrid ─► Top-N + "why"
  610 users)       80/20 split)      matrix         ─► SVD (SGD) ──┘
                                                                   │
                                Flask API (SQLite: users, ratings, reviews, watchlist)
                                                                   │
                     Next.js + Tailwind + Framer Motion (mobile-first UI, Firebase Google sign-in)
```

## Quick start

```bash
./setup.sh        # Python env, MovieLens download, trains + evaluates models (~40s), npm install
./dev.sh          # API on :5001, web app on http://localhost:3000
./dev.sh prod     # optimised build; use this for demos, it is much faster
```

To open the app on your phone, connect it to the same Wi-Fi and open `http://<your-laptop-ip>:3000` (find the IP with `ipconfig getifaddr en0`). The macOS firewall is on, so the first run asks whether **node** may accept incoming connections: click **Allow**. Only port 3000 needs to be reachable, because the web app proxies the API.

Requirements: Python 3.11–3.12 (`uv` recommended) and Node 20+.

## Adding API keys

The app works fully without keys. Posters are generated placeholder art, and sign-in falls back to a **guest profile** stored in the browser.

**1. TMDB posters, backdrops and overviews.** Put **one** of these in `backend/.env`:
```
TMDB_API_KEY=<v3 API key>              # or
TMDB_READ_TOKEN=<v4 read access token>
```
Restart the API. Posters then load as you browse. To prefetch the top 3000 titles in about a minute:
```bash
cd backend && .venv/bin/python -m scripts.fetch_tmdb        # add --all for the full catalogue
```

**2. Google sign-in (Firebase).**
1. Firebase console → *Add project* → *Build → Authentication → Get started* → enable **Google**.
2. *Project settings → General → Your apps → Add web app*, then copy the config into `frontend/.env.local`:
   ```
   NEXT_PUBLIC_FIREBASE_API_KEY=...
   NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=<project>.firebaseapp.com
   NEXT_PUBLIC_FIREBASE_PROJECT_ID=<project>
   NEXT_PUBLIC_FIREBASE_APP_ID=...
   ```
3. Put the same project ID in `backend/.env` as `FIREBASE_PROJECT_ID=<project>`. The API uses it to verify ID tokens; no service-account file is needed.
4. *Authentication → Settings → Authorized domains*: add your LAN IP or deploy domain if you open the app somewhere other than `localhost`.
5. Restart `./dev.sh`. *Profile → Continue with Google* then works, and anything rated as a guest moves to the Google account.

## The algorithms (`backend/recsys/`)

| Component | Implementation |
|---|---|
| Preprocessing | `data.py`: de-duplication, title/year parsing ("Matrix, The" → "The Matrix"), genre lists, normalised tags, TMDB/IMDb links, per-user 80/20 split |
| Baseline | `μ + b_u + b_i` with damped means; the fallback for every model |
| **Content-based** | TF-IDF over three spaces (genres; tags + title words; decade), combined cosine similarity, k-nearest-neighbour rating prediction |
| **Item-based CF** | Cosine similarity on baseline residuals with significance shrinkage (Sarwar et al. 2001), top-40 neighbours |
| **User-based CF** | The 40 most similar MovieLens users are found at request time, so new app users work instantly |
| **SVD** | Biased matrix factorisation trained with SGD, the same algorithm as `surprise.SVD` (Koren et al. 2009) written in NumPy with no compiled dependency. Hyperparameters: 50 factors, 25 epochs, lr 0.007, reg 0.05. New users are *folded in* with a closed-form ridge solve, so no retraining is needed |
| **Weighted hybrid** | `α·content + (1−α)·collab`. α and the collaborative partner are picked by grid search on a validation slice. The app then re-ranks the top-N by neighbourhood affinity (Deshpande & Karypis 2004) so lists reflect personal taste |
| Cold-start users | No ratings yet: popularity (Bayesian average × log votes) boosted by the languages and genres picked at onboarding and by recency |
| **Cold-start items** | New and Indian films from TMDB have no MovieLens ratings (see below). The content model places them through their genres, TMDB keywords and a language token; their TMDB rating (Bayesian-shrunk) stands in for the missing item bias; their taste affinity is the cosine between the film's TF-IDF row and the user's profile, **quantile-mapped** onto the MovieLens films' affinity scale so neither layer swamps the other |
| Languages | Picked languages, plus the share of a user's liked films in each language, add a ranking bonus; For You can also filter to one language or to new releases |
| Explanations | Each pick says *why*: "Because you liked X" (content) or "Fans of X loved this" (collaborative) |

### Two-layer catalogue

MovieLens is the training data the project requires, but it ends in 2018 and is almost entirely Hollywood. The served catalogue adds a **TMDB snapshot** (`backend/catalog/fresh.json`, about 3,900 films and 900 series):
- current trending titles and what's in Indian cinemas now
- upcoming releases
- recent global hits
- popular and most-voted Hindi, Kannada, Telugu, Tamil and Malayalam films
- each language's best-known and recently popular films for Korean, Japanese, Spanish, French, Chinese, Italian, German, Portuguese, Turkish, Thai, Russian, Marathi, Bengali and Punjabi
- **series**: trending shows, what's popular on Indian streaming, and each of 14 languages' best-known and recent shows (talk, news, reality and soap genres skipped)

Series are content-only items, like the new films: they have no MovieLens ratings, sit outside the evaluation, and are placed by TF-IDF on their genres, keywords, language and a "tv series" tag. TMDB numbers TV shows separately from films, so series carry their own id range (20,000,000 + TMDB TV id) and cache keys (`tv<id>`). They appear only where asked for: search, the Series page, the home rail, For You's *Series* chip and person pages. Every film list and the default recommendations stay films-only.

MovieLens has no language field, so `catalog/ml_languages.json` (from `python -m scripts.fetch_languages`) gives each MovieLens film its original language for serving. Training does not use it.

The snapshot is committed, so a fresh clone works without a TMDB key.

**Keeping it current.** With `AUTO_REFRESH_HOURS=24` in `backend/.env`, the server refreshes the layer itself. Once the snapshot is a day old it runs `scripts.refresh` as a low-priority background process, which re-fetches the TMDB lists into `backend/data/fresh.json` and retrains. When the new `artifacts/bundle.pkl` is written, the server loads it and swaps it in **without a restart**; requests keep being served throughout. A failed refresh keeps the current models and retries an hour later; the log is in `backend/data/refresh.log`. `GET /api/health` shows the snapshot's age and the refresh state. To refresh by hand:

```bash
cd backend && .venv/bin/python -m scripts.refresh   # ~4 min: fetch + retrain; a running server hot-reloads
```

Retraining by hand (`python -m scripts.train`) is also picked up live.

**Film pages** fetch cast, crew, the trailer (in the film's own language when there is one) and where to stream in India (JustWatch data via TMDB) on demand. They are cached for a week in `backend/data/tmdb_extras.json`. Person pages map an actor's or director's TMDB credits onto the catalogue, and search also finds people.

**Evaluation stays on MovieLens only**: the TMDB films have no held-out ratings to score. Only the production models are fitted on the extended catalogue.

### Results (held-out test set, 20,164 ratings)

| Model | RMSE | MAE | P@10 | R@10 | F1@10 |
|---|---|---|---|---|---|
| Baseline | 0.8851 | 0.6835 | 0.730 | 0.511 | 0.602 |
| Content-based (TF-IDF) | 0.8672 | 0.6625 | 0.761 | 0.528 | 0.624 |
| Item-based CF | 0.8539 | 0.6523 | 0.751 | 0.521 | 0.615 |
| User-based CF | 0.8666 | 0.6647 | 0.752 | 0.522 | 0.616 |
| SVD | 0.8610 | 0.6584 | 0.756 | 0.525 | 0.620 |
| **Weighted hybrid (α = 0.45)** | **0.8460** | **0.6470** | 0.759 | 0.526 | 0.621 |

Whole-catalogue top-10 ranking, where relevant means a held-out rating of ≥ 4★:

| Model | Catalogue P@10 | Catalogue R@10 |
|---|---|---|
| SVD | 0.037 | 0.029 |
| Weighted hybrid | 0.078 | 0.064 |
| Item-based CF | 0.113 | 0.091 |
| **Hybrid + neighbourhood-affinity re-rank (what the app serves)** | **0.160** | **0.122** |

P/R@10 in the first table follow the Surprise FAQ protocol: rank each user's held-out movies, where relevant means ≥ 3.5★. The full tables, the α tuning curve and all charts are on the in-app **Model Lab** page (`/lab`) and in `backend/notebooks/analysis.ipynb`.

Re-train any time with `cd backend && .venv/bin/python -m scripts.train`, which rewrites `artifacts/` and `metrics.json`.

## The app (`frontend/`)

- **Explore**: spotlight hero of what's trending now (rotating across languages), live countdowns to upcoming releases, "Talk of the Town", "Fresh in Cinemas", a rail per Indian language (your languages first), genre moods, then the all-time MovieLens Top 10, favourites and hidden gems.
- **Movie page**: parallax backdrop, a 4-step verdict scale (Pass, Decent, Loved it, Masterpiece) with a fine-tune slider and a written take, an animated community verdict split, *More like this* (content) and *Fans also loved* (collaborative).
- **For You**: hybrid picks with an **α slider**, a model switcher (Hybrid, Content, Item CF, User CF, SVD), filters (new releases, a language) and a per-pick reason and match score.
- **Onboarding**: pick languages and genres, then rate 5 movies to warm up the cold start.
- **Search** (`app/search.py`): exact, prefix, word-prefix, initials (`lotr`, `ddlj`), number words and roman numerals (`three idiots`, `toy story iii`), a year in the query (`premam 2015`) and trigram matching for typos (`intersteller`). Results rank by match quality, then popularity. Actors and directors come from TMDB. 40 real queries are pinned in `tests/test_search.py`.
- **Browse**: sort (popular, top rated, newest, trending, oldest, A–Z) and filter (type, language, genre, era, minimum rating) over the whole catalogue. Genre pages mix languages (no language takes more than half of each ten slots) and lift your own languages.
- **Series**: a home rail, a Series page with the same filters, season/episode/status on the detail page, cast, creators, trailer and where to stream.
- **Booking**: films in Indian cinemas now link to BookMyShow's showtimes for your city (`NEXT_PUBLIC_BMS_CITY`, default `bengaluru`). BookMyShow has no public per-film links, so the city page opens.
- **Watchlist, Profile** (taste DNA, verdict split, Google sign-in), **Model Lab**.

**Serving re-rank** (`app/engine.py`, on top of the evaluated hybrid):
- When a user's ratings are mostly of new films that collaborative filtering has no data for, the default α moves toward content in proportion (`alpha_effective`). A slider value is always used as given.
- Language preference comes from the share of liked films per language. Picked languages rank a full point above inferred ones, and languages absent from a clear profile drift down.
- A list holds at most two films from one series (no wall of sequels).

Mobile is the primary target: bottom tab bar, safe-area insets, a bottom-sheet rating dialog, snap-scrolling rails, a top bar that hides on scroll, and `prefers-reduced-motion` support. On desktop the layout switches to top navigation with hover states.

## API

`GET /api/health · /api/home · /api/lists/{popular|top_rated|trending|hidden_gems|new_releases|series|lang_xx}?genre=&offset= · /api/browse?sort=&genre=&lang=&kind=tv&year_from=&year_to=&min_rating=&prefer=&offset= · /api/filters · /api/languages · /api/search?q= · /api/movies/:id · /api/movies/:id/extras · /api/people/:id · /api/people/search?q= · /api/genres · /api/upcoming · /api/metrics · /api/onboarding`

Authenticated with `Authorization: Bearer <Firebase ID token>` or `X-Guest-Id: <uuid>`:
`GET|PATCH /api/me · POST /api/auth/merge · GET /api/me/ratings · PUT|DELETE /api/ratings/:id · GET /api/watchlist · PUT|DELETE /api/watchlist/:id · GET /api/recommendations?alpha=&model=&genre=&lang=&new=&kind=tv&n=`

## Tests

```bash
cd backend && .venv/bin/python -m pytest -q      # models, metrics maths, every endpoint as fresh guests
cd frontend && npx tsc --noEmit && npx eslint src && npx next build
```

## Prior work and open-source references

We looked at existing open-source MovieLens hybrids before building, and kept their common structure: TF-IDF content filtering, SVD-based collaborative filtering and a blend of the two.
- [Surprise](https://surprise.readthedocs.io/en/stable/matrix_factorization.html): our SVD uses the same biased-MF SGD update as `surprise.SVD`, and Precision@K/Recall@K use its FAQ protocol. Surprise's defaults are 100 factors, 20 epochs, lr 0.005 and reg 0.02; ours were tuned for this dataset.
- [niladrridas/Hybrid-Movie-Recommendation-System](https://github.com/niladrridas/Hybrid-Movie-Recommendation-System) (MIT): SVD + TF-IDF/cosine hybrid in a notebook. It's the same idea as ours, without an app or evaluation.
- [jadzoghaib/Movie-RecSys](https://github.com/jadzoghaib/Movie-RecSys): a larger hybrid on the same MovieLens dataset with a learning-to-rank stage; it reports P@10 ≈ 0.17. That's a useful reference point for our served P@10 of 0.160, but the evaluation protocols differ.
- No code was copied from these projects; everything here is written from scratch.
- **MovieLens** by GroupLens Research (F. M. Harper & J. A. Konstan, *ACM TiiS* 2015). The dataset is downloaded by `setup.sh` and not redistributed here.
- Papers: Sarwar et al. 2001 (item-based CF), Lops et al. 2011 (content-based), Koren et al. 2009 (matrix factorisation), Burke 2002 (hybrids), Deshpande & Karypis 2004 (item-based top-N).
- Release countdowns in `backend/data/upcoming.json` are editable sample data.
- Movie metadata and images come from TMDB. This product uses the TMDB API but is not endorsed or certified by TMDB.
