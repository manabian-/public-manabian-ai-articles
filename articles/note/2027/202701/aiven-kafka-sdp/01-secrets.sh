#!/usr/bin/env bash
set -euo pipefail
umask 077
scope=aiven-demo
databricks secrets create-scope "$scope"
databricks secrets put-secret "$scope" ca < ca.pem
databricks secrets put-secret "$scope" cert < service.cert
openssl pkcs8 -topk8 -nocrypt -in service.key |
  databricks secrets put-secret "$scope" key
databricks secrets list-secrets "$scope"
