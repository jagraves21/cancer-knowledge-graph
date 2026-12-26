from ckg_pubtator3.builder import load_misread_names


def test_the_list_is_well_formed():
	names = load_misread_names()

	assert len({(name.gene_id, name.text) for name in names}) == len(names)
	assert all(name.symbol and name.text and name.meaning for name in names)
	assert all((name.meant_gene_id is None) == (name.meant_symbol is None) for name in names)
	assert all(name.meant_gene_id != name.gene_id for name in names)


def test_a_symbol_always_has_the_same_id():
	pairs = {(name.symbol, name.gene_id) for name in load_misread_names()}
	pairs |= {(name.meant_symbol, name.meant_gene_id) for name in load_misread_names() if name.meant_symbol}

	assert len({symbol for symbol, _ in pairs}) == len(pairs)
