import { notFound } from "next/navigation";
import { InfiniteList } from "@/components/InfiniteList";

const TITLES: Record<string, string> = {
  popular: "Crowd Favourites",
  top_rated: "Top Rated",
  trending: "Talk Of The Town",
  hidden_gems: "Hidden Gems",
  new_releases: "Fresh In Cinemas",
  lang_hi: "Hindi Cinema",
  lang_kn: "Kannada Cinema",
  lang_te: "Telugu Cinema",
  lang_ta: "Tamil Cinema",
  lang_ml: "Malayalam Cinema",
};

export default async function BrowsePage({ params }: { params: Promise<{ list: string }> }) {
  const { list } = await params;
  if (!TITLES[list]) notFound();
  return <InfiniteList title={TITLES[list]} list={list} />;
}
