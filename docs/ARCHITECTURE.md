# Architecture (proposed)
Raw loan XES -> validated event records -> curated Parquet -> process mining and prefix feature generation -> trained models -> API -> dashboard. Batch first; Kafka replay and Spark streaming follow. Simulation consumes fitted activity duration and routing distributions. Optimization consumes explicit capacity and cost assumptions and is evaluated against simulation baselines. PostgreSQL stores application metadata; Redis is optional. Hive, HDFS and Airflow are planned, not configured. Use versioned schemas and artifacts. No direct dependency between model training and the HTTP service.

The offline path publishes immutable Parquet snapshots after PyArrow readback
and count reconciliation. An opt-in local BDA 2 utility adds SQL verification,
snapshot queries and bounded replay reconciliation using the same data contract.
[Warehouse and BDA 2 handoff](BDA2_HANDOFF.md)

The dashboard serves loan operations analytics only. Prediction and optimization outputs are advisory, not credit decisions. See [loan domain](LOAN_DOMAIN.md).
