# Databricks notebook source
scope = "aiven-demo"
topic = "sdp-demo"
broker = "kafka.example.com:12345"

opts = {
    "kafka.bootstrap.servers": broker,
    "kafka.security.protocol": "SSL",
    "kafka.ssl.truststore.type": "PEM",
    "kafka.ssl.truststore.certificates": dbutils.secrets.get(scope, "ca"),
    "kafka.ssl.keystore.type": "PEM",
    "kafka.ssl.keystore.certificate.chain": dbutils.secrets.get(scope, "cert"),
    "kafka.ssl.keystore.key": dbutils.secrets.get(scope, "key"),
}

(
    spark.createDataFrame([("hello-kafka",)], ["value"])
    .write.format("kafka")
    .options(**opts)
    .option("topic", topic)
    .option("kafka.max.block.ms", "30000")
    .save()
)
