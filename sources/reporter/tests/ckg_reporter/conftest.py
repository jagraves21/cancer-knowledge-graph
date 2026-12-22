import zipfile

import pytest

from ckg_reporter.download import ExporterFile, Manifest


PROJECT_HEADER = '"APPLICATION_ID","CORE_PROJECT_NUM","FULL_PROJECT_NUM","FY","PROJECT_TERMS","TOTAL_COST"\r\n'
FUNDING_HEADER = "APPLICATION_ID,FULL_PROJECT_NUM,FUNDING_ICS,FY,TOTAL_COST\r\n"
LINK_HEADER = '"PMID","PROJECT_NUMBER"\r\n'


def project_csv(year, count=200):
	"""A project file in ExPORTER's quoted style, with a field that holds line breaks."""
	lines = [PROJECT_HEADER]

	for number in range(count):
		core = f"R01CA{number:06d}"
		terms = "Cancer;\r\nLung" if number % 7 == 0 else 'say ""hi""'
		cost = "" if number % 5 == 0 else f'"{1000 + number}"'
		lines.append(f'"{year}{number:04d}","{core}","5{core}-03","{year}","{terms}",{cost}\r\n')

	return "".join(lines)


def funding_csv(year, count=200):
	"""A funding file in ExPORTER's unquoted style, with no CORE_PROJECT_NUM column."""
	lines = [FUNDING_HEADER]

	for number in range(count):
		lines.append(f"{year}{number:04d},5R01CA{number:06d}-03,NCI:{number}\\,{year},{number}\r\n")

	return "".join(lines)


def link_csv(count=50):
	return LINK_HEADER + "".join(f'"{30000000 + number}","R01CA{number:06d}"\r\n' for number in range(count))


def write_zip(path, members):
	path.parent.mkdir(parents=True, exist_ok=True)

	with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
		for name, text in members.items():
			archive.writestr(zipfile.ZipInfo(name, date_time=(2025, 1, 2, 3, 4, 6)), text.encode("utf-8"))

	return path


def entry(group, doc_type, year, file_name, *, to_year=0, created="2025-01-14T15:50:51", order=None):
	return {
		"file_id": year,
		"display_name": f"{group} {year}",
		"fy": year,
		"to_fy": to_year,
		"file_name": file_name,
		"created_date": created,
		"file_size": "~1MB",
		"file_type": "CSV",
		"file_group": group,
		"display_order": order if order is not None else year,
		"doc_type_code": doc_type,
		"doc_key_id": str(year),
	}


STUDY_CSV = (
	'"Core Project Number","ClinicalTrials.gov ID","Study","Study Status"\n'
	'"R01CA000001","NCT00000102","A ""quoted"" study","COMPLETED"\n'
	'"R01CA000001","NCT00000102","A ""quoted"" study","COMPLETED"\n'
	'"P01HL000002","NCT00000104","Two lines\nof title","RECRUITING"\n'
	'"","NCT00000105","No project","COMPLETED"\n'
)

PATENT_CSV = (
	'"PATENT_ID","PATENT_TITLE","PROJECT_ID","PATENT_ORG_NAME"\n'
	'"\t 1148459","FORMULATIONS","R01CA000001","OHIO STATE UNIVERSITY"\n'
	'"9446125","ANTIBODIES","R01CA000001","UNIV, A"\n'
	'"9446125","ANTIBODIES","P01HL000002","UNIV, A"\n'
	'"","NO ID","R01CA000001",""\n'
)


def details(created="2026-12-20T19:30:35.309Z", rows="3"):
	"""What GetGroupDetails answers for a whole-file group."""
	return {
		"file_id": 0, "display_name": None, "fy": 0, "to_fy": 0, "file_name": None, "created_date": created,
		"file_size": rows, "file_type": None, "file_group": None, "display_order": 0, "doc_type_code": None,
		"doc_key_id": None,
	}


class Site:
	"""A local stand-in for ExPORTER, served by ExporterMirrorServer."""

	def __init__(self, root):
		self.root = root
		self.manifest = Manifest(root)

	def add(self, entry, members):
		file = ExporterFile.from_entry(entry)
		write_zip(self.root / file.path, members)
		self.manifest.add_file(file, entry=entry)
		self.manifest.save()

		return file

	def add_whole(self, group, text, **options):
		"""Add a whole-file group's CSV, such as the patents."""
		file = ExporterFile.from_details(group, details(**options))
		path = self.root / file.path
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(text, encoding="utf-8")
		self.manifest.add_file(file, entry=file.entry)
		self.manifest.save()

		return file

	def remove(self, file):
		(self.root / file.path).unlink()
		del self.manifest.files[file.path]
		self.manifest.save()


@pytest.fixture
def site(tmp_path):
	site = Site(tmp_path / "site")

	site.add(entry("PROJECT", "EXPPRJ", 2023, "RePORTER_PRJ_C_FY2023.zip"), {"RePORTER_PRJ_C_FY2023.csv": project_csv(2023)})
	site.add(entry("PROJECT", "EXPPRJ", 2024, "RePORTER_PRJ_C_FY2024.zip"), {"RePORTER_PRJ_C_FY2024.csv": project_csv(2024)})
	site.add(
		entry("PROJECT", "EXPFND", 1985, "RePORTER_PRJFUNDING_C_FY1985_FY1999.zip", to_year=1999, order=1),
		{
			"RePORTER_PRJFUNDING_C_FY1985.csv": funding_csv(1985),
			"RePORTER_PRJFUNDING_C_FY1986.csv": funding_csv(1986),
		},
	)
	site.add(entry("LINK", "EXPPL", 2024, "RePORTER_PUBLNK_C_2024.zip"), {"RePORTER_PUBLNK_C_2024.csv": link_csv()})

	return site
