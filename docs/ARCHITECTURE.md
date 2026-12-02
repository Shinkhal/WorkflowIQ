# Architecture (proposed)
Raw loan XES -> validated event records -> curated Parquet -> process mining and prefix feature generation -> trained models -> API -> dashboard. Batch first; Kafka replay and Spark streaming follow. Simulation consumes fitted activity duration and routing distributions. Optimization consumes explicit capacity and cost assumptions and is evaluated against simulation baselines. PostgreSQL stores application metadata; Redis is optional. Hive, HDFS and Airflow are planned, not configured. Use versioned schemas and artifacts. No direct dependency between model training and the HTTP service.

The dashboard serves loan operations analytics only. Prediction and optimization outputs are advisory, not credit decisions. See [loan domain](LOAN_DOMAIN.md).
