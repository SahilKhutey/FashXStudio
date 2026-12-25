import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { queryKeys } from "../../app-shell/queryKeys";
import { fetchProductSizeChart } from "./api/productSizeApi";
import type {
  MeasurementUnit,
  ProductSizeChartResponse,
  SizeChartUnavailableResponse,
} from "./types/sizeChart";

/** Fetch verified merchant product size chart for a canonical garment or merchant product ID. */
export function useProductSizeChart(
  productId: string,
  unit?: MeasurementUnit,
) {
  return useQuery<
    ProductSizeChartResponse | SizeChartUnavailableResponse | null,
    Error
  >({
    queryKey: queryKeys.productSizeChart(productId, unit ?? "default"),
    queryFn: async () => {
      const res = await fetchProductSizeChart(productId, unit ? { unit } : undefined);
      return res ?? null;
    },
    enabled: Boolean(productId),
    staleTime: 5 * 60 * 1000,
    placeholderData: keepPreviousData,
  });
}
