import { useQuery } from "@tanstack/react-query";

import { api } from "../lib/api";
import type { Certificate, Paginated, PublicCertificate } from "../lib/types";

export function useMyCertificates(enabled = true) {
  return useQuery({
    queryKey: ["certificates", "mine"],
    queryFn: async () =>
      (await api.get<Paginated<Certificate>>("/certificates/", { params: { mine: true, page_size: 200 } })).data.results,
    enabled,
  });
}

export function useVerifyCertificate(code: string) {
  return useQuery({
    queryKey: ["certificates", "verify", code],
    queryFn: async () => (await api.get<PublicCertificate>(`/certificates/verify/${encodeURIComponent(code)}/`)).data,
    enabled: Boolean(code),
    retry: false,
  });
}
