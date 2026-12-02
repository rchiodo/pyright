from kafka.admin import KafkaAdminClient


valid = KafkaAdminClient(
    bootstrap_servers="test-broker:9092",
    request_timeout_ms=10000,
    api_version_auto_timeout_ms=10000,
)

invalid = KafkaAdminClient(nonexistent_timeout_ms=10000)
