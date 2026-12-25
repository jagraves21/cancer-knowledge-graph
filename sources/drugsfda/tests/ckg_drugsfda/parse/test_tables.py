import io
import zipfile

import pytest

from ckg_drugsfda.parse import BadRow, iter_rows

from ..conftest import drugs_zip


def read(tables, name):
	with zipfile.ZipFile(io.BytesIO(drugs_zip(tables))) as archive:
		return list(iter_rows(archive, name))


def test_reads_rows_by_column(tables):
	rows = read(tables, "Products")

	assert rows[2]["ActiveIngredient"] == "IMATINIB MESYLATE"  # the space after it is dropped
	assert rows[3]["Strength"] == '5%;"10%"'                   # quote marks are part of the value
	assert read(tables, "Applications")[0]["ApplPublicNotes"] is None


def test_columns_may_move_or_be_added(tables):
	tables["MarketingStatus_Lookup"] = ["New\tMarketingStatusDescription\tMarketingStatusID", "x\tPrescription\t1"]

	assert read(tables, "MarketingStatus_Lookup")[0]["MarketingStatusID"] == "1"


def test_a_missing_column_is_an_error(tables):
	tables["MarketingStatus_Lookup"][0] = "ID\tMarketingStatusDescription"

	with pytest.raises(ValueError, match="MarketingStatus_Lookup.txt has no column MarketingStatusID"):
		read(tables, "MarketingStatus_Lookup")


def test_reports_a_line_with_the_wrong_number_of_values(tables):
	tables["Applications"].insert(2, "000001\tNDA")
	rows = read(tables, "Applications")

	assert rows[1] == BadRow(3, "2 values for 4 columns")
	assert len(rows) == 5
