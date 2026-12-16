import { InfiniteList } from "@/components/InfiniteList";

export default async function GenrePage({ params }: { params: Promise<{ name: string }> }) {
  const name = decodeURIComponent((await params).name);
  return <InfiniteList title={name} list="popular" genre={name} showTabs />;
}
