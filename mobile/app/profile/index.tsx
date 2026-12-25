import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { type Href, useRouter } from "expo-router";
import { ProfileScreen } from "../../src/features/profile/screens/ProfileScreen";

export default function ShopperProfileRoute() {
  const router = useRouter();

  return (
    <View style={styles.container}>
      <View style={styles.header}>
        <Pressable
          onPress={() => {
            if (router.canGoBack()) {
              router.back();
            } else {
              router.replace("/settings" as Href);
            }
          }}
          accessibilityRole="button"
          accessibilityLabel="Back from shopper profile"
          style={styles.backBtn}
        >
          <Text style={styles.backText}>← Back</Text>
        </Pressable>
        <Text style={styles.headerTitle}>Style &amp; Shopping Profile</Text>
      </View>
      <ProfileScreen />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: "#F9FAFB" },
  header: {
    flexDirection: "row",
    alignItems: "center",
    paddingHorizontal: 16,
    paddingVertical: 12,
    backgroundColor: "#FFFFFF",
    borderBottomWidth: 1,
    borderBottomColor: "#E5E7EB",
    gap: 12,
  },
  backBtn: { paddingVertical: 4, paddingRight: 8 },
  backText: { fontSize: 15, fontWeight: "600", color: "#111827" },
  headerTitle: { fontSize: 17, fontWeight: "700", color: "#111827" },
});
