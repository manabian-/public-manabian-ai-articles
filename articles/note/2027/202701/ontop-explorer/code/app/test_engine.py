"""Run from this folder after packaging the Java libraries."""

import json
from pathlib import Path
from unittest import TestCase
from engine import start, checked, Invalid


class QueryPolicy(TestCase):
    @classmethod
    def setUpClass(cls):
        start()

    def test_samples(self):
        for q in json.loads(Path("examples.json").read_text()):
            with self.subTest(q=q):
                self.assertTrue(checked(q).endswith("LIMIT 100"))

    def test_denied(self):
        for q in [
            "DELETE WHERE { ?s ?p ?o }",
            "ASK { ?s ?p ?o }",
            "SELECT * WHERE { SERVICE <https://example.org/> { ?s ?p ?o } }",
            "SELECT * FROM <urn:test> WHERE { ?s ?p ?o }",
            "SELECT * WHERE { GRAPH ?g { ?s ?p ?o } }",
            "SELECT * WHERE { ?s ?p ?o } LIMIT 101",
            "SELECT * WHERE { ?s ?p ?o . ?s ?q ?z }",
            "SELECT * WHERE { ?s <urn:p> ?x . ?y <urn:p2> ?z }",
            "SELECT * WHERE {" + " ?s <urn:p> ?x . " * 7 + "}",
            "SELECT * WHERE { ?s ?p ?o . FILTER EXISTS { SERVICE <urn:s> { ?e ?f ?g } } }",
        ]:
            with self.subTest(q=q), self.assertRaises(Invalid):
                checked(q)
