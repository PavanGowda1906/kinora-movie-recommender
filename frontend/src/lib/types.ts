export type Reason = { type: "content" | "collaborative" | "taste" | "popular"; text: string; movieId?: number };

export type Movie = {
  id: number;
  title: string;
  year: number | null;
  genres: string[];
  rating: number;
  score: number;
  votes: number;
  poster: string | null;
  backdrop: string | null;
  lang?: string | null;
  source?: "movielens" | "tmdb";
  release_date?: string | null;
  match?: number;
  role?: string;
  kind?: "movie" | "tv";
  predicted?: number;
  content_score?: number;
  collab_score?: number;
  reason?: Reason;
  my_rating?: number;
  review?: string | null;
};

export type Review = { rating: number; review: string; updated_at: number; name: string | null; photo: string | null; kind: string };

export type MovieDetail = Movie & {
  tags: string[];
  language: string | null;
  overview: string | null;
  runtime: number | null;
  tagline: string | null;
  imdbId: string | null;
  tmdbId: number | null;
  distribution: number[];
  similar: Movie[];
  also_liked: Movie[];
  reviews: Review[];
  my_rating?: { rating: number; review: string | null } | null;
  in_watchlist?: boolean;
  in_theatres?: boolean;
  tmdb_url?: string | null;
  seasons?: number | null;
  episodes?: number | null;
  status?: string | null;
};

export type User = {
  id: string;
  kind: "guest" | "google";
  name: string | null;
  email: string | null;
  photo: string | null;
  genres: string[];
  languages: string[];
  onboarded: boolean;
};

export type Me = {
  user: User;
  stats: { ratings: number; watchlist: number };
  taste: { genres: { genre: string; weight: number }[]; average: number | null; count: number };
};

export type Recs = {
  mode: string;
  alpha: number;
  alpha_effective?: number;
  alpha_tuned?: number;
  collaborative: string;
  n_ratings: number;
  items: Movie[];
};

export type Upcoming = {
  id: string;
  title: string;
  release: string;
  headline: string;
  tmdbId?: number;
  movieId?: number;
  lang?: string | null;
  backdrop?: string | null;
  poster?: string | null;
  palette?: [string, string];
};

export type Language = { code: string; name: string };

export type ModelMetrics = {
  rmse: number | null;
  mae: number | null;
  k: number;
  test_items: { precision: number; recall: number; f1: number } | null;
  catalog: { precision: number; recall: number; f1: number };
};

export type Metrics = {
  dataset: { name: string; movies: number; users: number; ratings: number; sparsity: number; train: number; test: number };
  tuning: { collaborative: string; alpha: number; alphas: number[]; curves: Record<string, number[]> };
  results: Record<string, ModelMetrics>;
  trained_at: string;
  train_seconds: number;
};

export type Provider = { name: string; logo: string | null };

export type MovieExtras = {
  cast: { id: number | null; name: string; character: string | null; photo: string | null }[];
  crew: { id: number | null; name: string; job: string }[];
  trailer: { key: string; name: string | null; type: string | null } | null;
  providers: { link: string | null; stream: Provider[]; rent: Provider[]; buy: Provider[]; region: string } | null;
};

export type Person = {
  id: number;
  name: string;
  photo: string | null;
  bio: string | null;
  known_for: string | null;
  born: string | null;
  died: string | null;
  place: string | null;
  total: number;
  movies: Movie[];
};
