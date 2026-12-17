import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { type Href, router } from "expo-router";

/**
 * Multi-item Saved Looks creation is gated until backend /wardrobe/looks
 * endpoints and database migrations are deployed and verified on Postgres.
 */
export default function CreateLookRoute() {
  return (
    <View style={styles.container}>
      <Text style={styles.title} accessibilityRole="header">
        Saved looks coming soon
      </Text>
      <Text style={styles.message}>
        Multi-item look collections are not enabled in this release yet. You can
        still save individual garments and try-on renders in My Closet and view
        your try-on history in Looks.
      </Text>
      <Pressable
        style={styles.primaryButton}
        onPress={() => {
          if (router.canGoBack()) {
            router.back();
          } else {
            router.replace("/(tabs)/closet" as Href);
          }
        }}
        accessibilityRole="button"
        accessibilityLabel="Return to Closet"
      >
        <Text style={styles.primaryButtonText}>Back to My Closet</Text>
      </Pressable>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    justifyContent: "center",
    padding: 24,
    backgroundColor: "#FFFFFF",
    gap: 12,
  },
  title: {
    fontSize: 22,
    fontWeight: "700",
    color: "#111827",
  },
  message: {
    fontSize: 15,
    lineHeight: 22,
    color: "#4B5563",
  },
  primaryButton: {
    marginTop: 8,
    backgroundColor: "#111827",
    paddingVertical: 14,
    paddingHorizontal: 20,
    borderRadius: 10,
    alignItems: "center",
  },
  primaryButtonText: {
    color: "#FFFFFF",
    fontSize: 15,
    fontWeight: "600",
  },
});
