"""Turn the FDA's tables into rows for each Parquet table."""

from ..parse import BadRow, iter_rows, member_name, parse_date, split_form, split_ingredients


APPLICATIONS = "applications"
PRODUCTS = "products"
SUBMISSIONS = "submissions"

# Every table's columns, with their DuckDB types.
TABLES = {
	APPLICATIONS: {
		"appl_no": "VARCHAR",
		"appl_type": "VARCHAR",
		"sponsor": "VARCHAR",
		"first_approved": "DATE",
		"notes": "VARCHAR",
	},
	PRODUCTS: {
		"appl_no": "VARCHAR",
		"product_no": "VARCHAR",
		"drug_name": "VARCHAR",
		"active_ingredients": "VARCHAR[]",
		"form": "VARCHAR",
		"route": "VARCHAR",
		"strength": "VARCHAR",
		"marketing_status": "VARCHAR",
	},
	SUBMISSIONS: {
		"appl_no": "VARCHAR",
		"submission_type": "VARCHAR",
		"submission_no": "INTEGER",
		"status": "VARCHAR",
		"status_date": "DATE",
		"class_code": "VARCHAR",
		"class_description": "VARCHAR",
		"review_priority": "VARCHAR",
		"orphan": "BOOLEAN",
		"notes": "VARCHAR",
	},
}


class Reader:
	"""Reads the ZIP's tables into rows, keeping a list of the lines left out in ``invalid``."""

	def __init__(self, archive):
		self.archive = archive
		self.invalid = []

	def rows(self):
		"""``{table: rows}`` for every table of ``TABLES``, each sorted by its IDs."""
		submissions = self._submissions()

		return {
			APPLICATIONS: self._applications(submissions),
			PRODUCTS: self._products(),
			SUBMISSIONS: submissions,
		}

	def _applications(self, submissions):
		first = {}

		for row in submissions:
			approved = row["submission_type"] == "ORIG" and row["status"] == "AP" and row["status_date"]

			if approved:
				first[row["appl_no"]] = min(approved, first.get(row["appl_no"], approved))

		rows = self._read("Applications", lambda row: {
			"appl_no": row["ApplNo"],
			"appl_type": row["ApplType"],
			"sponsor": row["SponsorName"],
			"first_approved": first.get(row["ApplNo"]),
			"notes": row["ApplPublicNotes"],
		})

		return sorted(rows, key=lambda row: row["appl_no"])

	def _products(self):
		names = dict(self._read(
			"MarketingStatus_Lookup", lambda row: (row["MarketingStatusID"], row["MarketingStatusDescription"])
		))
		statuses = dict(self._read(
			"MarketingStatus",
			lambda row: ((row["ApplNo"], row["ProductNo"]), names.get(row["MarketingStatusID"], row["MarketingStatusID"])),
		))

		def product(row):
			form, route = split_form(row["Form"])

			return {
				"appl_no": row["ApplNo"],
				"product_no": row["ProductNo"],
				"drug_name": row["DrugName"],
				"active_ingredients": split_ingredients(row["ActiveIngredient"]),
				"form": form,
				"route": route,
				"strength": row["Strength"],
				"marketing_status": statuses.get((row["ApplNo"], row["ProductNo"])),
			}

		return sorted(self._read("Products", product), key=lambda row: (row["appl_no"], row["product_no"] or ""))

	def _submissions(self):
		classes = dict(self._read(
			"SubmissionClass_Lookup",
			lambda row: (
				row["SubmissionClassCodeID"],
				(row["SubmissionClassCode"], row["SubmissionClassCodeDescription"]),
			),
		))
		properties = self._read(
			"SubmissionPropertyType",
			lambda row: (
				(row["ApplNo"], row["SubmissionType"], row["SubmissionNo"]),
				row["SubmissionPropertyTypeCode"] == "Orphan",
			),
		)
		orphans = {key for key, orphan in properties if orphan}

		def submission(row):
			code, description = classes.get(row["SubmissionClassCodeID"], (None, None))

			return {
				"appl_no": row["ApplNo"],
				"submission_type": row["SubmissionType"],
				"submission_no": int(row["SubmissionNo"]),
				"status": row["SubmissionStatus"],
				"status_date": parse_date(row["SubmissionStatusDate"]),
				"class_code": code,
				"class_description": description,
				"review_priority": row["ReviewPriority"],
				"orphan": (row["ApplNo"], row["SubmissionType"], row["SubmissionNo"]) in orphans,
				"notes": row["SubmissionsPublicNotes"],
			}

		return sorted(
			self._read("Submissions", submission),
			key=lambda row: (row["appl_no"], row["submission_type"] or "", row["submission_no"]),
		)

	def _read(self, table, convert):
		"""Every row of ``table`` through ``convert``; a line that cannot be read goes to ``invalid``."""
		rows = []

		for number, row in enumerate(iter_rows(self.archive, table), start=1):
			if isinstance(row, BadRow):
				self._leave_out(table, f"line {row.line}", row.error)
				continue

			try:
				if "ApplNo" in row and row["ApplNo"] is None:
					raise ValueError("no ApplNo")

				rows.append(convert(row))
			except (ValueError, TypeError) as error:
				self._leave_out(table, f"row {number}", str(error))

		return rows

	def _leave_out(self, table, where, error):
		self.invalid.append({"file": member_name(table), "where": where, "error": error})
