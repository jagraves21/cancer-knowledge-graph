from ckg_pubmed.models.codegen import DATE_BASE_CLASSES, generator_config


def test_generator_config():
	config = generator_config("pubmed_250101.dtd")

	assert config.source_name == "pubmed_250101.dtd"
	assert config.base_classes == DATE_BASE_CLASSES
	assert "i" in config.ignored_elements
	assert any("CompleteDateView" in line for line in config.imports)
