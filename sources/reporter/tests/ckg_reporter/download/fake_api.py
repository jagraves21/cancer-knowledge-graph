"""A stand-in for the RePORTER API's project search, for tests."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def project(appl_id, fiscal_year, added, **fields):
	"""An API project record with the fields fetch_recent reads."""
	core = fields.pop("core", f"R01CA{appl_id:06d}")
	record = {
		"appl_id": appl_id,
		"subproject_id": None,
		"fiscal_year": fiscal_year,
		"project_num": f"5{core}-03",
		"core_project_num": core,
		"activity_code": core[:3],
		"award_type": "5",
		"project_num_split": {"appl_type_code": "5", "support_year": "03"},
		"organization": {"org_name": "UNIV A", "org_city": "Boston", "org_country": "UNITED STATES", "org_state": "MA", "org_duns": ["123", "456"], "org_ipf_code": "99", "dept_type": "PATHOLOGY"},
		"organization_type": {"name": "SCHOOLS OF MEDICINE"},
		"agency_ic_admin": {"code": "CA", "abbreviation": "NCI", "name": "National Cancer Institute"},
		"agency_ic_fundings": [
			{"abbreviation": "NCI", "code": "CA", "total_cost": 900.0},
			{"abbreviation": "NCATS", "code": "TR", "total_cost": 100.0},
		],
		"award_amount": 1000,
		"direct_cost_amt": 700,
		"indirect_cost_amt": 300,
		"principal_investigators": [
			{"profile_id": 1, "first_name": "Ann", "middle_name": "B", "last_name": "Smith", "is_contact_pi": False},
			{"profile_id": 2, "first_name": "Carl", "middle_name": "", "last_name": "Doe", "is_contact_pi": True},
		],
		"program_officers": [{"first_name": "Pat", "middle_name": "", "last_name": "Lee", "full_name": "Pat  Lee"}],
		"spending_categories_desc": None,
		"project_start_date": "2022-09-07T00:00:00",
		"project_end_date": "2027-08-31T00:00:00",
		"budget_start": "2026-09-01T00:00:00",
		"budget_end": "2027-08-31T00:00:00",
		"award_notice_date": "2026-09-11T00:00:00",
		"opportunity_number": "RFA-CA-21-056",
		"full_study_section": {"srg_code": "ZCA1", "name": "ZCA1-SRB-K(M2)"},
		"project_title": "A title",
		"arra_funded": "N",
		"cfda_code": "93.393",
		"funding_mechanism": "Non-SBIR/STTR",
		"date_added": added,
	}
	record.update(fields)

	return record


class FakeApi:
	"""Serve ``projects`` through ``POST /v2/projects/search``, as RePORTER does.

	It honours ``fiscal_years`` and ``date_added`` (``to_date`` given as a
	bare date means midnight at its start, as on NIH's site) and refuses
	an ``offset`` past ``max_offset``. Each request body is recorded,
	and the size of each reply.
	"""

	def __init__(self, projects, max_offset=14_999):
		self.projects = projects
		self.max_offset = max_offset
		self.requests = []
		self.sent = []
		api = self

		class Handler(BaseHTTPRequestHandler):
			def do_POST(self):
				body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
				api.requests.append(body)

				if self.path != "/v2/projects/search":
					return self._reply(404, {"message": "Not found"})

				if body.get("offset", 0) > api.max_offset:
					return self._reply(400, {"message": f"Requested limit exceeded. Maximum offset is {api.max_offset}."})

				found = sorted((item for item in api.projects if api.matches(item, body["criteria"])), key=lambda item: item["appl_id"])
				page = found[body.get("offset", 0):body.get("offset", 0) + body.get("limit", 50)]
				self._reply(200, {"meta": {"total": len(found)}, "results": page})

			def _reply(self, status, value):
				data = json.dumps(value).encode()
				api.sent.append(len(data))
				self.send_response(status)
				self.send_header("Content-Type", "application/json")
				self.send_header("Content-Length", str(len(data)))
				self.end_headers()
				self.wfile.write(data)

			def log_message(self, *args):
				pass

		self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
		self._thread = threading.Thread(target=self._server.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True)

	@staticmethod
	def matches(item, criteria):
		if "fiscal_years" in criteria and item["fiscal_year"] not in criteria["fiscal_years"]:
			return False

		added = criteria.get("date_added")

		if added:
			start = added["from_date"] if "T" in added["from_date"] else added["from_date"] + "T00:00:00"
			end = added["to_date"] if "T" in added["to_date"] else added["to_date"] + "T00:00:00"

			if not start <= item["date_added"][:19] <= end:
				return False

		return True

	@property
	def url(self):
		host, port = self._server.server_address[:2]

		return f"http://{host}:{port}/"

	def __enter__(self):
		self._thread.start()
		return self

	def __exit__(self, *exc_info):
		self._server.shutdown()
		self._server.server_close()
