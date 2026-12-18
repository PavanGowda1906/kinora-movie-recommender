import { Suspense } from "react";
import { BrowseView } from "@/components/BrowseView";

export default async function GenrePage({ params }: { params: Promise<{ name: string }> }) {
  const name = decodeURIComponent((await params).name);
  return (
    <Suspense>
      <BrowseView title={name} subtitle="Films from every language. Sort and filter below." fixed={{ genre: name }} />
    </Suspense>
  );
}
