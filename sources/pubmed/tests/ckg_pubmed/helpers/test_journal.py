from ckg_pubmed.helpers import Journal, get_journal


def test_journal(modern):
	assert get_journal(modern) == Journal(
		title="Journal of Synthetic Oncology",
		iso_abbreviation="J Synth Oncol",
		medline_ta="J Synth Oncol",
		nlm_unique_id="999999999",
		issn="1234-5678",
		issn_type="Electronic",
		issn_linking="1234-5678",
		country="England",
		volume="12",
		issue="3",
	)


def test_sparse_journal(revised):
	journal = get_journal(revised)

	assert journal.medline_ta == "Revised J"
	assert journal.title is None
	assert journal.issn is None
	assert journal.issn_type is None
	assert journal.volume is None


def test_real_journal(baseline):
	journal = get_journal(baseline["23306"])

	assert journal.title == "Experimentelle Pathologie"
	assert journal.issue == "1-2"
	assert journal.issn_type == "Print"
