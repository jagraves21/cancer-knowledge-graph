"""Lazy, read-only object views over XML elements.

A view wraps one element and exposes its children and attributes as
Python attributes. Nothing is parsed up front: each attribute is read
from the element the first time it is accessed and then cached.

View classes are usually generated from a DTD (see ``ckg_dtd.codegen``)
but can be written by hand::

	class Author(XmlView):
		tag = "Author"
		last_name = child("LastName", "?")
		valid = attribute("ValidYN", default="Y")

	class LastName(TextView):
		tag = "LastName"

Child descriptors name their view class as a string. The name is looked
up in the module that defines the owning class, so classes can refer to
each other in any order, including recursively.
"""

import sys
import xml.etree.ElementTree as ET

from .formatting import pretty_xml


CARDINALITIES = ("1", "?", "*", "+")


class XmlViewError(LookupError):
	"""Raised when an element does not match what its view expects."""


class MissingChildError(XmlViewError):
	"""Raised when a required child element is absent."""


class MissingAttributeError(XmlViewError):
	"""Raised when a required attribute is absent."""


class XmlView:
	"""Base class for a view over one XML element.

	Subclasses set ``tag`` to the element name they wrap.
	"""

	tag: str = ""

	def __init__(self, element):
		if self.tag and element.tag != self.tag:
			raise ValueError(
				f"{type(self).__name__} expects <{self.tag}>, "
				f"got <{element.tag}>"
			)

		self._element = element

	@classmethod
	def from_xml(cls, source):
		"""Create a view from an XML string or bytes."""
		return cls(ET.fromstring(source))

	@property
	def element(self):
		"""The wrapped element."""
		return self._element

	def to_xml(self):
		"""Return the wrapped element as indented XML."""
		return pretty_xml(self._element)

	def __eq__(self, other):
		return type(self) is type(other) and self._element is other._element

	def __hash__(self):
		return hash((type(self), id(self._element)))

	def __repr__(self):
		return f"<{type(self).__name__}>"


class TextView(XmlView):
	"""View over an element that contains text.

	``value`` is the element's text, including the text of inline child
	elements (such as ``<i>`` or ``<sup>``), with runs of whitespace
	collapsed to a single space. An empty element has the value ``""``.
	"""

	@property
	def value(self):
		try:
			return self.__dict__["_value"]
		except KeyError:
			value = " ".join("".join(self._element.itertext()).split())
			self.__dict__["_value"] = value
			return value

	def __str__(self):
		return self.value

	def __repr__(self):
		return f"<{type(self).__name__} {self.value!r}>"


class CollectionView(XmlView):
	"""View over an element whose content is one repeated child.

	Subclasses set ``items`` to the name of the list attribute holding
	the repeated children. The view then supports ``len``, iteration
	and indexing.
	"""

	items: str = ""

	def _items(self):
		return getattr(self, self.items)

	def __iter__(self):
		return iter(self._items())

	def __len__(self):
		return len(self._items())

	def __getitem__(self, index):
		return self._items()[index]

	def __repr__(self):
		return f"<{type(self).__name__} len={len(self)}>"


class _CachedDescriptor:
	"""Non-data descriptor that stores its value on the instance.

	After the first access the value lives in the instance ``__dict__``,
	which takes precedence over this descriptor.
	"""

	def __set_name__(self, owner, name):
		self.owner = owner
		self.name = name

	def __get__(self, instance, owner=None):
		if instance is None:
			return self

		value = self._read(instance)
		instance.__dict__[self.name] = value

		return value

	def _read(self, instance):
		raise NotImplementedError


class child(_CachedDescriptor):
	"""Descriptor for child elements with the given tag.

	Args:
		tag: Child element name.
		cardinality: ``"1"`` (required), ``"?"`` (optional),
			``"*"`` (zero or more) or ``"+"`` (one or more).
		view: Name of the view class for the child, looked up in the
			module that defines the owning class. Defaults to ``tag``.

	Returns, on access:
		``"1"``: a view; raises ``MissingChildError`` if absent.
		``"?"``: a view or None.
		``"*"``: a list of views, possibly empty.
		``"+"``: a non-empty list of views; raises ``MissingChildError``
		if there are none.

	A ``"1"`` or ``"?"`` child that occurs more than once raises
	``XmlViewError``, because the document does not match its DTD.
	"""

	def __init__(self, tag, cardinality="1", view=None):
		if cardinality not in CARDINALITIES:
			raise ValueError(
				f"cardinality must be one of {CARDINALITIES}, "
				f"got {cardinality!r}"
			)

		self.tag = tag
		self.cardinality = cardinality
		self.view = view or tag
		self._view_class = None

	@property
	def view_class(self):
		"""The view class for this child, resolved on first use."""
		if self._view_class is None:
			module = sys.modules[self.owner.__module__]

			try:
				self._view_class = getattr(module, self.view)
			except AttributeError:
				raise NameError(
					f"View class {self.view!r} for "
					f"{self.owner.__name__}.{self.name} is not defined "
					f"in {self.owner.__module__}"
				) from None

		return self._view_class

	@property
	def is_list(self):
		return self.cardinality in ("*", "+")

	def _read(self, instance):
		elements = instance.element.findall(self.tag)
		where = f"<{instance.element.tag}>/<{self.tag}>"

		if not elements and self.cardinality in ("1", "+"):
			raise MissingChildError(f"Required element missing: {where}")

		view_class = self.view_class

		if self.is_list:
			return [view_class(element) for element in elements]

		if len(elements) > 1:
			raise XmlViewError(
				f"Expected at most one {where}, found {len(elements)}"
			)

		return view_class(elements[0]) if elements else None


class attribute(_CachedDescriptor):
	"""Descriptor for an attribute of the wrapped element.

	Args:
		name: Attribute name in the XML.
		required: Raise ``MissingAttributeError`` when absent.
		default: Value returned when the attribute is absent and not
			required (the DTD's default or fixed value, if any).

	Values are returned as strings.
	"""

	def __init__(self, name, required=False, default=None):
		self.xml_name = name
		self.required = required
		self.default = default

	def _read(self, instance):
		value = instance.element.get(self.xml_name)

		if value is not None:
			return value

		if self.required:
			raise MissingAttributeError(
				f"Required attribute missing: "
				f"<{instance.element.tag} {self.xml_name}=...>"
			)

		return self.default
