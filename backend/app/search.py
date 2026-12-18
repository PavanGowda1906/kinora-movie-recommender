"""Title search tuned for how people actually type film names on a phone.

Each film is indexed under several *variants* of its title (display title,
original title, MovieLens a.k.a. titles, and each of those without a leading
article). A query is scored against every variant by the best matching tier:

    100  exact title                       "the godfather", "godfather"
     80  title starts with the query       "pushpa 2" → Pushpa 2 - The Rule
     70  every word starts a title word    "kgf 2", "harry potter"
     90  same letters, spacing ignored     "walle" → WALL·E
     60  squashed prefix / initials        "spiderman", "lotr", "ddlj"
     55  every word, spelling-tolerant     "baahubali beginning"
     50  squashed match at a word start    "dark night" → The Dark Knight
   ≤40  character-trigram similarity      "intersteller", "shawshenk"

then popularity (0–15) breaks ties, long titles lose a little, and a year in
the query ("premam 2015") boosts that year. Normalisation folds accents,
"&"/"and", number words ("three" → 3) and roman numerals ("iii" → 3), and
joins dotted initials ("K.G.F" → kgf).
"""
from __future__ import annotations

import re
import unicodedata

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer

_NUMBERS = {w: str(i) for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen twenty".split())}
_ROMAN = {"ii": "2", "iii": "3", "iv": "4", "vi": "6", "vii": "7", "viii": "8", "ix": "9"}
_ARTICLES = {"the", "a", "an"}
_YEAR = re.compile(r"^(19[0-9]{2}|20[0-4][0-9])$")


def normalize(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = re.sub(r"['’`]", "", s).replace("&", " and ")
    toks = re.sub(r"[^a-z0-9]+", " ", s).split()
    toks = [_NUMBERS.get(t, _ROMAN.get(t, t)) for t in toks]
    out, run = [], []
    for t in toks + [""]:               # join runs of single letters: "k g f" → "kgf"
        if len(t) == 1 and t.isalpha():
            run.append(t)
            continue
        if run:
            out.extend(["".join(run)] if len(run) > 1 else run)
            run = []
        if t:
            out.append(t)
    return out


def squash(s: str) -> str:
    """No spaces, doubled letters collapsed: "baahubali" = "bahubali", "walle" = "wall e"."""
    return re.sub(r"(.)\1+", r"\1", s.replace(" ", ""))


def _aka_split(title: str) -> list[str]:
    """MovieLens "Amelie (Fabuleux destin d'Amélie Poulain, Le)" → main title + alternates."""
    parts = [title]
    m = re.match(r"^(.+?) \(((?:a\.k\.a\. )?[^()]+)\)$", title)
    if m:
        parts = [m.group(1), m.group(2).removeprefix("a.k.a. ")]
    out = []
    for p in parts:
        m = re.match(r"^(.+), (The|A|An|Les|La|Le|Il|Das|Die|Der|El)$", p)
        out.append(f"{m.group(2)} {m.group(1)}" if m else p)
    return out


class TitleIndex:
    def __init__(self, titles: list[list[str]], years: np.ndarray, popularity: np.ndarray):
        """titles[i] = raw title strings for film i (display, original, ...); popularity in 0..1."""
        self.years, self.pop = years, popularity
        self.var_item: list[int] = []
        self.var_toks: list[list[str]] = []
        self.var_str: list[str] = []
        self.var_sq: list[str] = []
        self.var_starts: list[set[int]] = []     # squashed offsets where a word starts
        self.var_initials: list[str] = []
        self.blob: list[str] = [""] * len(titles)  # all squashed variants, for a cheap prefilter
        fz_item: list[int] = []
        fz_key: list[str] = []
        for i, raw in enumerate(titles):
            seen = set()
            for t in (v for r in raw if r for v in _aka_split(r)):
                main = re.split(r":| - ", t)[0]
                toks, main_toks = normalize(t), normalize(main)
                variants = [(toks, main_toks)]
                if len(toks) > 1 and toks[0] in _ARTICLES:
                    variants.append((toks[1:], main_toks[1:] if main_toks[:1] == toks[:1] else main_toks))
                for vt, mt in variants:
                    key = " ".join(vt)
                    if not vt or key in seen:
                        continue
                    seen.add(key)
                    sq_c = squash(key)
                    starts_c, acc = set(), ""    # word starts on the collapsed string
                    for tok in vt:
                        k = len(squash(acc))
                        starts_c.add(k - 1 if acc and acc[-1] == tok[0] else k)
                        acc += tok
                    self.var_item.append(i)
                    self.var_toks.append(vt)
                    self.var_str.append(key)
                    self.var_sq.append(sq_c)
                    self.var_starts.append(starts_c)
                    self.var_initials.append("".join(w[0] for w in mt) if len(mt) > 1 else "")
                    self.blob[i] += " " + sq_c
                    fz_item.append(i)
                    fz_key.append(sq_c)
                    if mt and mt != vt:                 # also the main title alone ("devara" of "Devara: Part 1")
                        fz_item.append(i)
                        fz_key.append(squash(" ".join(mt)))
        self.fz_item = np.array(fz_item)
        self._cv = CountVectorizer(analyzer="char", ngram_range=(3, 3), binary=True, dtype=np.float32)
        self._grams = self._cv.fit_transform([f" {s} " for s in fz_key]).tocsr()
        self._gram_n = np.asarray(self._grams.sum(axis=1)).ravel()

    def search(self, q: str, n: int = 24) -> list[int]:
        toks = normalize(q)
        year = None
        if len(toks) > 1 and _YEAR.match(toks[-1]):
            year = int(toks.pop())
        if not toks:
            return []
        qs, qsq = " ".join(toks), squash(" ".join(toks))
        tok_sq = [squash(t) for t in toks]
        best = np.zeros(len(self.blob))
        jac = None

        # fuzzy tier for every variant at once (sparse trigram overlap → Jaccard)
        if len(qsq) >= 4:
            qv = self._cv.transform([f" {qsq} "])
            qn = qv.sum()
            if qn:
                inter = np.asarray((self._grams @ qv.T).todense()).ravel()
                jac = inter / (self._gram_n + qn - inter)
                hit = jac >= 0.5
                np.maximum.at(best, self.fz_item[hit], 40 * jac[hit])

        first = tok_sq[0][:3]
        for v, i in enumerate(self.var_item):
            if first not in self.blob[i] and not (len(toks) == 1 and self.var_initials[v] == toks[0]):
                continue
            vt, s, sq = self.var_toks[v], self.var_str[v], self.var_sq[v]
            if s == qs:
                score = 100
            elif s.startswith(qs + " "):
                score = 80
            elif sq == qsq and len(qsq) >= 3:
                score = 90
            elif _all_prefix(toks, vt):
                score = 70 + 5 * (qs in s)
            elif len(qsq) >= 3 and (sq.startswith(qsq) or (len(toks) == 1 and self.var_initials[v] == toks[0])):
                score = 60
            elif len(toks) > 1 and _all_prefix(tok_sq, [squash(t) for t in vt]):
                score = 55
            elif len(qsq) >= 4 and any(sq.startswith(qsq, p) for p in self.var_starts[v]):
                score = 50
            else:
                continue
            score -= min(6, max(0, len(vt) - len(toks)))
            if score > best[i]:
                best[i] = score

        if not best.any() and 4 <= len(qsq) <= 8 and jac is not None:
            # nothing matched a short word: accept looser spellings ("devra" → Devara), best guesses first
            hit = jac >= 0.34
            np.maximum.at(best, self.fz_item[hit], 40 * jac[hit])

        if year is not None:
            best = np.where(best > 0, best + np.where(self.years == year, 40, -10), 0)
        cand = np.flatnonzero(best > 0)
        final = best[cand] + 15 * self.pop[cand]
        return cand[np.argsort(-final)][:n].tolist()


def _all_prefix(q: list[str], words: list[str]) -> bool:
    used = set()
    for t in q:
        for j, w in enumerate(words):
            if j not in used and w.startswith(t):
                used.add(j)
                break
        else:
            return False
    return True
