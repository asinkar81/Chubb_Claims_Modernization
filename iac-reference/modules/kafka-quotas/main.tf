# Module: kafka-quotas (ADR-001, ADR-007, INF-G5)
# Enforces 3-6 AZ brokers (RF=3, min.isr=2, unclean.leader.election=false), 25 MB/s ingress and 50 MB/s egress quotas, and Cluster Linking/MM2.
variable "kafka_cluster_id" { type = string }
variable "ingress_mb_per_sec" { type = number }
variable "egress_mb_per_sec" { type = number }
variable "private_endpoint_id" { type = string }
