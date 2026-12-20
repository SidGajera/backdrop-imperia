"use client";

import { useEffect } from "react";
import { trackMarketingEvent } from "@/lib/analytics";

type ListViewTrackerProps = {
  listId: string;
  listName: string;
  itemIds: string[];
};

export function ListViewTracker({ listId, listName, itemIds }: ListViewTrackerProps) {
  const signature = itemIds.join(",");

  useEffect(() => {
    void trackMarketingEvent("view_item_list", {
      item_list_id: listId,
      item_list_name: listName,
      items: signature ? signature.split(",").map((id) => ({ item_id: id })) : [],
    });
  }, [listId, listName, signature]);

  return null;
}
