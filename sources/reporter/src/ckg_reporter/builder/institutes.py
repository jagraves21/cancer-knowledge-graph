"""One name per funding institute, for ``projects.parquet``'s ``funding_ics``.

ExPORTER names the institutes that fund an award by acronym (``NCI``) in
most years, but by two-letter code (``CA``) in FY2013 to FY2018, and in
those years both spellings appear in the same file. Older files also
name some institutes' former divisions (``DCT``, NCI's Division of Cancer
Treatment) or former names (``NCCAM``, now ``NCCIH``).

``INSTITUTE_NAMES`` maps each such name to the acronym NIH uses today,
the one the RePORTER API gives as ``abbreviation`` in
``agency_ic_fundings``. Codes follow the API's own pairs of ``code`` and
``abbreviation`` (checked against it in December 2026), so a code that
belonged to a division, such as ``CM``, maps to its institute as the API
does. Any name not listed here is kept as ExPORTER wrote it.
"""


# Two-letter codes, as the RePORTER API pairs them with acronyms.
CODES = {
	"AA": "NIAAA",
	"AG": "NIA",
	"AI": "NIAID",
	"AO": "NIAID",
	"AR": "NIAMS",
	"AT": "NCCIH",
	"BC": "NCI",
	"CA": "NCI",
	"CB": "NCI",
	"CD": "ODCDC",
	"CE": "NCIPC",
	"CI": "CID",
	"CK": "NCEZID",
	"CL": "CLC",
	"CM": "NCI",
	"CN": "NCI",
	"CO": "NCI",
	"CP": "NCI",
	"CT": "CIT",
	"DA": "NIDA",
	"DC": "NIDCD",
	"DD": "NCBDDD",
	"DE": "NIDCR",
	"DK": "NIDDK",
	"DP": "NCCDPHP",
	"EB": "NIBIB",
	"EH": "NCEH",
	"ES": "NIEHS",
	"EY": "NEI",
	"FD": "FDA",
	"GH": "CGH",
	"GM": "NIGMS",
	"HB": "NHLBI",
	"HC": "NHLBI",
	"HD": "NICHD",
	"HG": "NHGRI",
	"HL": "NHLBI",
	"HR": "NHLBI",
	"HS": "AHRQ",
	"HV": "NHLBI",
	"IP": "NCIRD",
	"LM": "NLM",
	"MD": "NIMHD",
	"MH": "NIMH",
	"NR": "NINR",
	"NS": "NINDS",
	"OH": "NIOSH",
	"PC": "NCI",
	"PS": "NCHHSTP",
	"RR": "NCRR",
	"SC": "NCI",
	"TP": "COTPER",
	"TR": "NCATS",
	"TS": "ATSDR",
	"TW": "FIC",
}

# Former divisions and former names in older files, under today's acronym.
FORMER_NAMES = {
	# NCI's divisions and office, FY1985 to FY2000.
	"DCBD": "NCI",  # Division of Cancer Biology and Diagnosis (code CB)
	"DCCPS": "NCI",  # Division of Cancer Control and Population Sciences (code PC)
	"DCE": "NCI",  # Division of Cancer Etiology
	"DCPC": "NCI",  # Division of Cancer Prevention and Control (code CN)
	"DCT": "NCI",  # Division of Cancer Treatment (code CM)
	"NCI BC": "NCI",  # Division of Basic Sciences (code BC)
	"NCI SC": "NCI",  # Division of Clinical Sciences (code SC)
	"ODNCI": "NCI",  # Office of the Director, NCI (code CO)
	# NHLBI's divisions and office, FY1985 to FY2000.
	"DBDR": "NHLBI",  # Division of Blood Diseases and Resources (code HB)
	"DECA": "NHLBI",  # Division of Epidemiology and Clinical Applications (code HC)
	"DHVD": "NHLBI",  # Division of Heart and Vascular Diseases (code HV)
	"DLD": "NHLBI",  # Division of Lung Diseases
	"ODHLBI": "NHLBI",  # Office of the Director, NHLBI
	# Institutes and centers since renamed.
	"NCBDD": "NCBDDD",
	"NCCAM": "NCCIH",
	"NCMHD": "NIMHD",
	"NIADDK": "NIDDK",
}

INSTITUTE_NAMES = {**CODES, **FORMER_NAMES}
