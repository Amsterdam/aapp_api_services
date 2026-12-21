QUERY = """
query BlogBaseInfo($nodeID: Int!) {
  nodeByID(id: $nodeID){
    ... on Blog {
          id
          changedDate
    }
  }
}
"""
