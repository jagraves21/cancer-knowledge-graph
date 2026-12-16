import gzip

import pytest

from ckg_utils.rdf import RDF, IRI, Literal, NTriplesWriter, literal


S = IRI("http://example.org/s")
P = IRI("http://example.org/p")


def test_writes_plain_file(tmp_path):
	path = tmp_path / "out.nt"

	with NTriplesWriter(path) as writer:
		writer.write(S, P, Literal('say "hi"\n'))
		writer.write_all([(S, RDF.type, IRI("http://example.org/C"))])

	assert writer.count == 2
	assert path.read_text(encoding="utf-8") == (
		'<http://example.org/s> <http://example.org/p> "say \\"hi\\"\\n" .\n'
		"<http://example.org/s> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <http://example.org/C> .\n"
	)
	assert not (tmp_path / "out.nt.part").exists()


def test_gzip_output_is_deterministic(tmp_path):
	for name in ("a.nt.gz", "b.nt.gz"):
		with NTriplesWriter(tmp_path / name) as writer:
			writer.write(S, P, literal(1))

	assert (tmp_path / "a.nt.gz").read_bytes() == (tmp_path / "b.nt.gz").read_bytes()
	assert gzip.decompress((tmp_path / "a.nt.gz").read_bytes()).endswith(b'"1"^^<http://www.w3.org/2001/XMLSchema#integer> .\n')


def test_error_leaves_nothing(tmp_path):
	path = tmp_path / "out.nt.gz"

	with pytest.raises(RuntimeError):
		with NTriplesWriter(path) as writer:
			writer.write(S, P, literal(1))
			raise RuntimeError

	assert list(tmp_path.iterdir()) == []


def test_subject_must_be_iri(tmp_path):
	with NTriplesWriter(tmp_path / "x.nt") as writer:
		with pytest.raises(TypeError):
			writer.write(Literal("x"), P, literal(1))


def test_output_parses_with_rdflib(tmp_path):
	rdflib = pytest.importorskip("rdflib")
	path = tmp_path / "out.nt"
	tricky = 'tab\t quote" backslash\\ bell\x07 unicode é 😀'

	with NTriplesWriter(path) as writer:
		writer.write(S, P, Literal(tricky))
		writer.write(S, P, Literal("chat", language="fr"))
		writer.write(S, P, literal(2024, "gYear"))

	graph = rdflib.Graph().parse(path, format="nt")

	assert len(graph) == 3
	assert rdflib.Literal(tricky) in set(graph.objects())
