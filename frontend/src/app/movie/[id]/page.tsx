import { MovieView } from "./MovieView";

export default async function MoviePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <MovieView id={Number(id)} />;
}
