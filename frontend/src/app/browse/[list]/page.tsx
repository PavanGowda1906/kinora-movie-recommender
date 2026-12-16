import { notFound } from "next/navigation";
import { InfiniteList } from "@/components/InfiniteList";

const TITLES: Record<string, string> = {
  popular: "Crowd Favourites",
  top_rated: "Top Rated",
  trending: "Talk Of The Town",
  hidden_gems: "Hidden Gems",
};

export default async function BrowsePage({ params }: { params: Promise<{ list: string }> }) {
  const { list } = await params;
  if (!TITLES[list]) notFound();
  return <InfiniteList title={TITLES[list]} list={list} />;
}
