from io import StringIO
from pathlib import Path

from lxml import etree

from ....exceptions import DTDParseError

from ...interface import Parser
from ....model import (
	AnyContent,
	Attribute,
	AttributeDefault,
	AttributeType,
	Choice,
	ContentModel,
	DTD,
	ElementReference,
	EmptyContent,
	MixedContent,
	Occurrence,
	Pcdata,
	Sequence,
)


class LxmlParser(Parser):
	"""DTD parser implemented using lxml."""

	@property
	def identifier(self) -> str:
		"""Return the parser identifier."""

		return "lxml"

	def parse_string(self, source: str) -> DTD:
		"""Parse DTD source supplied as a string."""

		try:
			dtd = etree.DTD(StringIO(source))
		except etree.DTDParseError as error:
			raise DTDParseError(str(error)) from error

		return self._build_dtd(dtd)

	def parse_file(self, path: str | Path) -> DTD:
		"""Parse a DTD from a local file."""

		path = Path(path)

		if not path.is_file():
			raise FileNotFoundError(path)

		try:
			dtd = etree.DTD(str(path))
		except etree.DTDParseError as error:
			raise DTDParseError(str(error)) from error

		return self._build_dtd(dtd)

	def _build_dtd(self, source: etree.DTD) -> DTD:
		"""Build a ckg_dtd model from an lxml DTD."""

		dtd = DTD()

		for declaration in source.iterelements():
			content_model = self._content_model(declaration)

			dtd.add_element(
				declaration.name,
				content_model,
			)

			for attribute_declaration in declaration.iterattributes():
				dtd.add_attribute(
					declaration.name,
					self._attribute(attribute_declaration),
				)

		return dtd

	def _content_model(self, declaration: object) -> ContentModel:
		"""Convert an lxml element declaration to a content model."""

		element_type = declaration.type

		if element_type == "empty":
			return EmptyContent()

		if element_type == "any":
			return AnyContent()

		if element_type == "mixed":
			return self._mixed_content(declaration.content)

		if element_type == "element":
			return self._content(declaration.content)

		raise ValueError(
			f"Unsupported lxml element declaration type: {element_type!r}"
		)

	def _content(self, declaration: object) -> ContentModel:
		"""Convert an lxml content declaration node."""

		node_type = declaration.type

		if node_type == "element":
			content: ContentModel = ElementReference(declaration.name)

		elif node_type == "pcdata":
			content = Pcdata()

		elif node_type == "seq":
			content = Sequence(self._terms(declaration, "seq"))

		elif node_type == "or":
			content = Choice(self._terms(declaration, "or"))

		else:
			raise ValueError(
				f"Unsupported lxml content declaration type: {node_type!r}"
			)

		return self._apply_occurrence(content, declaration.occur)

	def _terms(self, declaration: object, node_type: str) -> tuple[ContentModel, ...]:
		"""Return the terms of a sequence or choice as one flat tuple.

		lxml stores ``(A, B, C)`` as nested pairs ``(A, (B, C))``. Pairs
		of the same kind without an occurrence indicator are spliced
		into their parent, which does not change the meaning.
		"""

		terms: list[ContentModel] = []

		for node in (declaration.left, declaration.right):
			if node.type == node_type and node.occur == "once":
				terms.extend(self._terms(node, node_type))
			else:
				terms.append(self._content(node))

		return tuple(terms)

	def _mixed_content(self, declaration: object) -> MixedContent:
		"""Convert an lxml mixed-content declaration."""

		names: list[str] = []
		seen: set[str] = set()

		def visit(node: object | None) -> None:
			if node is None:
				return

			if node.type == "element":
				if node.name not in seen:
					seen.add(node.name)
					names.append(node.name)
				return

			if node.type in ("pcdata", "seq", "or"):
				visit(node.left)
				visit(node.right)
				return

			raise ValueError(
				f"Unsupported lxml mixed-content declaration type: "
				f"{node.type!r}"
			)

		visit(declaration)

		return MixedContent.from_names(tuple(names))

	def _apply_occurrence(
		self,
		content: ContentModel,
		occurrence: str,
	) -> ContentModel:
		"""Apply an lxml occurrence indicator to a content model."""

		if occurrence == "once":
			return content

		if occurrence == "opt":
			return Occurrence.optional(content)

		if occurrence == "mult":
			return Occurrence.zero_or_more(content)

		if occurrence == "plus":
			return Occurrence.one_or_more(content)

		raise ValueError(
			f"Unsupported lxml occurrence indicator: {occurrence!r}"
		)

	def _attribute(self, declaration: object) -> Attribute:
		"""Convert an lxml attribute declaration."""

		attribute_type = self._attribute_type(declaration)
		attribute_default = self._attribute_default(declaration)

		return Attribute(
			name=declaration.name,
			type=attribute_type,
			default=attribute_default,
		)

	def _attribute_type(self, declaration: object) -> AttributeType:
		"""Convert an lxml attribute type."""

		type_name = declaration.type

		if type_name == "cdata":
			return AttributeType.cdata()

		if type_name == "id":
			return AttributeType.id()

		if type_name == "idref":
			return AttributeType.idref()

		if type_name == "idrefs":
			return AttributeType.idrefs()

		if type_name == "entity":
			return AttributeType.entity()

		if type_name == "entities":
			return AttributeType.entities()

		if type_name == "nmtoken":
			return AttributeType.nmtoken()

		if type_name == "nmtokens":
			return AttributeType.nmtokens()

		if type_name == "enumeration":
			return AttributeType.enumeration(
				tuple(declaration.itervalues())
			)

		if type_name == "notation":
			return AttributeType.notation(
				tuple(declaration.itervalues())
			)

		raise ValueError(
			f"Unsupported lxml attribute type: {type_name!r}"
		)

	def _attribute_default(
		self,
		declaration: object,
	) -> AttributeDefault:
		"""Convert an lxml attribute default declaration."""

		default_type = declaration.default

		if default_type == "required":
			return AttributeDefault.required()

		if default_type == "implied":
			return AttributeDefault.implied()

		if default_type == "fixed":
			return AttributeDefault.fixed(
				declaration.default_value,
			)

		if default_type == "none":
			return AttributeDefault.with_value(
				declaration.default_value,
			)

		raise ValueError(
			f"Unsupported lxml attribute default type: {default_type!r}"
		)



