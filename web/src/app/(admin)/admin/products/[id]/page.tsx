import { notFound } from "next/navigation";
import { ProductEditor } from "@/components/admin/product-editor";

export default async function AdminEditProductPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const numId = Number(id);
  if (!Number.isFinite(numId) || numId <= 0) {
    notFound();
  }
  return <ProductEditor productId={numId} />;
}
