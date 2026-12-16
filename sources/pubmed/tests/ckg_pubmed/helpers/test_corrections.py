from ckg_pubmed.helpers import CommentCorrection, get_comments_corrections


def test_comments_corrections(modern):
	assert get_comments_corrections(modern) == [
		CommentCorrection(ref_type="RetractionIn", pmid="99000005", ref_source="J Synth Oncol. 2025;13(1):1."),
		CommentCorrection(ref_type="CommentIn", pmid=None, ref_source="J Synth Oncol. 2024;12(4):9."),
	]


def test_no_comments_corrections(revised):
	assert get_comments_corrections(revised) == []
