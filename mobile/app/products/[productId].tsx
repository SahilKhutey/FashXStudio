import React from "react";
import { Redirect, useLocalSearchParams } from "expo-router";

/**
 * Legacy /products/:productId route preserved for deep links.
 * Redirects to the canonical /garment/:id screen.
 */
export default function ProductDetailRedirectRoute() {
  const { productId } = useLocalSearchParams<{ productId?: string }>();
  if (!productId) {
    return <Redirect href={"/(tabs)/explore" as never} />;
  }
  return <Redirect href={`/garment/${productId}` as never} />;
}
