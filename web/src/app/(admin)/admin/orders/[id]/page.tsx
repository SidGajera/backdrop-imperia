import { notFound } from "next/navigation";
import { OrderDetailView } from "@/components/admin/order-detail-view";

export default async function AdminOrderDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const numId = Number(id);
  if (!Number.isFinite(numId) || numId <= 0) {
    notFound();
  }
  return <OrderDetailView orderId={numId} />;
}
