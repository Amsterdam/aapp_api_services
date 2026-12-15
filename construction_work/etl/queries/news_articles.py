QUERY = """
query NewsArticles($paragraphId: Int!, $page: Int!) {
  view(paragraphId: $paragraphId, page: $page) {
    name
   ... on View {
      id
      name
      nodes {
        ... on News {
          id
          tag {
            id
            name
          }
          summaryIntroductory
          title
          changedDate
          publicationDate
          path
          content {
            ... on ParagraphGrid {
              id
              rows {
                content {
                  ... on ParagraphDdsRichText {
                    id
                    content
                  }
                }
              }
            }
          }
          image {
            ... on Image {
              id
              src
              alt
              description
            }
          }
        }
      }
      itemsPerPage
      highlightedNumber
    }
    pagination {
      totalPages
      previousPage
      nextPage
      enabled
      currentPage
    }
  }
}
"""
