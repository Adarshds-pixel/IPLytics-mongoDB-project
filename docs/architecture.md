# Architecture and scaling notes

```mermaid
flowchart LR
    A[matches.csv] --> C[pandas cleaning and type conversion]
    B[deliveries.csv] --> C
    C -->|50,000 document batches| D[(MongoDB IPLytics)]
    D --> E[matches collection]
    D --> F[deliveries collection]
    E --> G[Aggregation pipelines]
    F --> G
    G --> H[Streamlit and Plotly dashboard]
```

The main design references match documents from delivery documents by `id` and `match_id`. Season, venue, and date are denormalized into deliveries so common charts can filter and group without a join. The alternate embedded design is built by `scripts/embedded_design.py` for comparison.

## Replication and sharding concepts

Replication keeps copies of the same data on multiple MongoDB members. A replica set can provide automatic failover and additional read capacity; it does not split the stored dataset into smaller pieces.

Sharding partitions data across multiple servers. If the project grows beyond one server's storage or write capacity, a hashed `match_id` shard key on deliveries is a reasonable first experiment because it distributes matches across shards. Queries scoped to one match can target a shard. Queries grouped across every season or batter may contact multiple shards and merge their results. The shard key should be validated against the actual query mix before deployment. The local demo uses a single MongoDB server and does not configure replication or sharding.
