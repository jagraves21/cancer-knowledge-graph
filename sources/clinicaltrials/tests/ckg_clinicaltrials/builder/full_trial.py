"""A made-up trial with every field the build reads, in the site's JSON."""


def full_trial():
	return {
		"protocolSection": {
			"identificationModule": {
				"nctId": "NCT00000135",
				"nctIdAliases": ["NCT00000999"],
				"orgStudyIdInfo": {"id": "ABC-1"},
				"secondaryIdInfos": [
					{"id": "5R01CA123456-07A1", "type": "NIH", "link": "https://reporter.nih.gov/"},
					{"id": "N01CM62208", "type": "NIH"},
					{"id": "577", "type": "NIH"},
					{"id": "R01XX999999", "type": "OTHER_GRANT", "domain": "A Foundation"},
					{"id": "NCI-2012-01560", "type": "REGISTRY"},
				],
				"briefTitle": "Drug A for Lung Cancer",
				"officialTitle": "A Phase 1/2 Study of Drug A",
				"acronym": "ALC",
			},
			"statusModule": {
				"overallStatus": "TERMINATED",
				"whyStopped": "Slow enrollment",
				"startDateStruct": {"date": "2019-05"},
				"primaryCompletionDateStruct": {"date": "2021-06-30", "type": "ACTUAL"},
				"completionDateStruct": {"date": "2027-01", "type": "ESTIMATED"},
				"studyFirstSubmitDate": "2019-04-01",
				"studyFirstPostDateStruct": {"date": "2019-04-03", "type": "ACTUAL"},
				"resultsFirstPostDateStruct": {"date": "2022-02-01", "type": "ACTUAL"},
				"lastUpdatePostDateStruct": {"date": "2023-03-04", "type": "ACTUAL"},
			},
			"sponsorCollaboratorsModule": {
				"leadSponsor": {"name": "A University", "class": "OTHER"},
				"collaborators": [{"name": "National Cancer Institute (NCI)", "class": "NIH"}],
			},
			"conditionsModule": {"conditions": ["Lung Cancer", "NSCLC"]},
			"designModule": {
				"studyType": "INTERVENTIONAL",
				"phases": ["PHASE1", "PHASE2"],
				"designInfo": {
					"allocation": "RANDOMIZED",
					"interventionModel": "PARALLEL",
					"primaryPurpose": "TREATMENT",
					"maskingInfo": {"masking": "DOUBLE"},
				},
				"enrollmentInfo": {"count": 42, "type": "ACTUAL"},
			},
			"armsInterventionsModule": {
				"interventions": [
					{"type": "DRUG", "name": "Drug A 10 mg", "otherNames": ["A-1"]},
					{"type": "PROCEDURE"},
				],
			},
			"eligibilityModule": {"sex": "ALL", "minimumAge": "18 Years"},
			"contactsLocationsModule": {
				"locations": [
					{"facility": "One", "country": "United States"},
					{"facility": "Two", "country": "Canada"},
					{"facility": "Three", "country": "United States"},
					{"facility": "Four"},
				],
			},
			"referencesModule": {
				"references": [
					{"pmid": "111", "type": "DERIVED"},
					{"pmid": "222", "type": "BACKGROUND"},
					{"type": "BACKGROUND", "citation": "A book."},
				],
			},
		},
		"derivedSection": {
			"conditionBrowseModule": {
				"meshes": [{"id": "D008175", "term": "Lung Neoplasms"}],
				"ancestors": [{"id": "D009369", "term": "Neoplasms"}],
			},
			"interventionBrowseModule": {"meshes": [{"id": "C416835", "term": "drug A"}]},
		},
		"hasResults": True,
	}


def withheld_trial():
	"""A trial the site lists with almost nothing: the fewest modules a real one has."""
	return {
		"protocolSection": {
			"identificationModule": {"nctId": "NCT00000235"},
			"statusModule": {
				"overallStatus": "WITHHELD",
				"studyFirstSubmitDate": "2020-01-01",
				"studyFirstPostDateStruct": {"date": "2020-01-02", "type": "ACTUAL"},
			},
			"sponsorCollaboratorsModule": {},
		},
		"hasResults": False,
	}
