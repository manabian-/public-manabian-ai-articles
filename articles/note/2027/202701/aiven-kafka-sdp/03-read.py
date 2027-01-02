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

from pyspark import pipelines as dp

@dp.table(name="probe_result")
@dp.expect_or_fail("matches_probe", "payload = 'hello-kafka'")
def probe_result():
    return (
        spark.readStream.format("kafka")
        .options(**opts)
        .option("subscribe", topic)
        .option("startingOffsets", "earliest")
        .load()
        .selectExpr("CAST(value AS STRING) AS payload", "offset")
    )
