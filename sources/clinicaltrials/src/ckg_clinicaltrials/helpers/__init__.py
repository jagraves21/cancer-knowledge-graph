"""Plain values and small dataclasses from a trial.

Each function takes a trial as ``ckg_clinicaltrials.parse`` yields it.
Codes, such as ``PHASE2`` and ``RECRUITING``, are kept as the site
writes them. A value the trial does not give is ``None``, or an empty
list.
"""

from .design import Design, Enrollment, get_design, get_enrollment, get_phases, get_study_type
from .eligibility import Eligibility, get_eligibility
from .grants import AGENCY_TYPES, Grant, core_project_num, get_grants
from .identification import get_acronym, get_brief_title, get_nct_id, get_nct_id_aliases, get_official_title, get_org_study_id
from .interventions import Intervention, get_interventions
from .locations import get_countries, get_site_count
from .references import Publication, get_publications
from .sponsors import Sponsor, get_collaborators, get_lead_sponsor
from .status import (
	TrialDate,
	get_completion_date,
	get_first_posted,
	get_first_submitted,
	get_last_updated,
	get_primary_completion_date,
	get_results_first_posted,
	get_start_date,
	get_status,
	get_why_stopped,
	has_results,
)
from .terms import MeshTerm, get_condition_mesh, get_conditions, get_intervention_mesh


__all__ = [
	"Design",
	"Enrollment",
	"get_design",
	"get_enrollment",
	"get_phases",
	"get_study_type",

	"Eligibility",
	"get_eligibility",

	"AGENCY_TYPES",
	"Grant",
	"core_project_num",
	"get_grants",

	"get_acronym",
	"get_brief_title",
	"get_nct_id",
	"get_nct_id_aliases",
	"get_official_title",
	"get_org_study_id",

	"Intervention",
	"get_interventions",

	"get_countries",
	"get_site_count",

	"Publication",
	"get_publications",

	"Sponsor",
	"get_collaborators",
	"get_lead_sponsor",

	"TrialDate",
	"get_completion_date",
	"get_first_posted",
	"get_first_submitted",
	"get_last_updated",
	"get_primary_completion_date",
	"get_results_first_posted",
	"get_start_date",
	"get_status",
	"get_why_stopped",
	"has_results",

	"MeshTerm",
	"get_condition_mesh",
	"get_conditions",
	"get_intervention_mesh",
]
