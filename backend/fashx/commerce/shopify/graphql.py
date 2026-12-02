PRODUCTS_QUERY = """
query FashXProducts($first: Int!, $after: String) {
  products(first: $first, after: $after) {
    pageInfo {
      hasNextPage
      endCursor
    }
    edges {
      cursor
      node {
        id
        title
        description
        handle
        vendor
        productType
        status
        createdAt
        updatedAt
        onlineStoreUrl
        featuredImage {
          url
          altText
          width
          height
        }
        images(first: 20) {
          edges {
            node {
              url
              altText
              width
              height
            }
          }
        }
        variants(first: 100) {
          pageInfo {
            hasNextPage
            endCursor
          }
          edges {
            node {
              id
              title
              sku
              price
              compareAtPrice
              availableForSale
              inventoryItem {
                id
                tracked
              }
            }
          }
        }
      }
    }
  }
}
"""

INVENTORY_LEVELS_QUERY = """
query FashXInventoryLevels($inventoryItemId: ID!, $after: String) {
  inventoryItem(id: $inventoryItemId) {
    id
    tracked
    inventoryLevels(first: 100, after: $after) {
      pageInfo {
        hasNextPage
        endCursor
      }
      edges {
        node {
          id
          isActive
          location {
            id
            name
          }
          quantities(names: ["available"]) {
            name
            quantity
          }
        }
      }
    }
  }
}
"""
