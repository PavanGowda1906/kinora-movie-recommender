import { notFound } from "next/navigation";
import { Suspense } from "react";
import { BrowseView } from "@/components/BrowseView";
import { InfiniteList } from "@/components/InfiniteList";

const TITLES: Record<string, string> = {
  popular: "Crowd Favourites",
  top_rated: "Top Rated",
  trending: "Talk Of The Town",
  hidden_gems: "Hidden Gems",
  new_releases: "Fresh In Cinemas",
};

const LANG: Record<string, string> = {
  hi: "Hindi", kn: "Kannada", te: "Telugu", ta: "Tamil", ml: "Malayalam", en: "English", ja: "Japanese", ko: "Korean",
  fr: "French", es: "Spanish", zh: "Chinese", it: "Italian", de: "German", ru: "Russian", pt: "Portuguese",
  mr: "Marathi", bn: "Bengali", pa: "Punjabi", tr: "Turkish", th: "Thai", sv: "Swedish", da: "Danish",
};

export default async function BrowsePage({ params }: { params: Promise<{ list: string }> }) {
  const { list } = await params;
  if (list === "series") {
    return (
      <Suspense>
        <BrowseView title="Series" subtitle="Shows from around the world. Sort and filter below." fixed={{ kind: "tv" }} />
      </Suspense>
    );
  }
  if (list === "all") {
    return (
      <Suspense>
        <BrowseView title="All movies" subtitle="The whole catalogue. Sort and filter by language, genre, era and rating." />
      </Suspense>
    );
  }
  const code = list.startsWith("lang_") ? list.slice(5) : null;
  if (code && /^[a-z]{2}$/.test(code)) {
    return (
      <Suspense>
        <BrowseView title={`${LANG[code] ?? code.toUpperCase()} Cinema`} fixed={{ lang: code }} />
      </Suspense>
    );
  }
  if (!TITLES[list]) notFound();
  return <InfiniteList title={TITLES[list]} list={list} />;
}
