"use client";

import { useCallback } from "react";
import useSWR, { mutate } from "swr";
import { api } from "./api";
import { toast } from "./toast";
import type { Me, Movie } from "./types";

export function useMe() {
  return useSWR<Me>("/me");
}

export function useWatchlist() {
  return useSWR<{ items: Movie[] }>("/watchlist");
}

const isUserKey = (k: unknown) =>
  typeof k === "string" && (k.startsWith("/me") || k.startsWith("/recommendations") || k.startsWith("/watchlist") || k.startsWith("/movies/"));

export function useActions() {
  const rate = useCallback(async (movieId: number, rating: number, review?: string | null) => {
    await api(`/ratings/${movieId}`, { method: "PUT", json: { rating, review } });
    mutate(isUserKey);
  }, []);

  const unrate = useCallback(async (movieId: number) => {
    await api(`/ratings/${movieId}`, { method: "DELETE" });
    mutate(isUserKey);
  }, []);

  const toggleWatch = useCallback(async (movie: Pick<Movie, "id" | "title">, on: boolean) => {
    await api(`/watchlist/${movie.id}`, { method: on ? "PUT" : "DELETE" });
    toast(on ? `Added “${movie.title}” to your watchlist` : `Removed from watchlist`);
    mutate(isUserKey);
  }, []);

  return { rate, unrate, toggleWatch };
}
