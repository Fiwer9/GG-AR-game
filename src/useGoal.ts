import { useQuery, useMutation } from "@tanstack/react-query"

import { feature, api, cache, type S } from "./api/client"
export type Item = S["ShopItemResponse"] & Partial<S["CatalogCard"]>
export function useGoal() {
  const remote = feature("goal")
  type Goal = S["Goal"] | null
  const read = useQuery({
    refetchInterval: 15000,
    queryKey: ["/me/goal"],
    enabled: remote,
    queryFn: () => api<Goal>("/me/goal"),
  })
  const update = useMutation({
    onMutate: () => cache.cancelQueries({ queryKey: ["/me/goal"] }),
    mutationFn: (id: string | null) =>
      id
        ? api<Goal>("/me/goal", "PUT", { kind: id.split(":")[0], id: Number(id.split(":")[1]) })
        : api<Goal>("/me/goal", "DELETE"),
    onSuccess: (result) => cache.setQueryData(["/me/goal"], result ?? null),
  })
  return {
    pending: update.isPending || read.isPending,
    goal: read.data ? read.data.kind + ":" + read.data.id : null,
    change: (id: string | null) => {
      if (!update.isPending) update.mutate(id)
    },
    error: !!(read.error || update.error),
  }
}
