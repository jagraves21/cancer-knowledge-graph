"""Pull the records changed since the last bulk update file into one file."""

import logging
from datetime import datetime, timezone

from ckg_utils.download import format_md5_sidecar, md5_file
from ckg_utils.io import write_text_atomic
from ckg_utils.progress import Progress

from ..files import ArticleSetWriter, check_dtd, find_doctype
from ..parse import iter_articles
from ..sample import keep_pmid
from .manifest import Manifest


logger = logging.getLogger(__name__)

RECENT = "recent"


def fetch_recent(client, root, start, end, *, rate=None, salt="", now=None, progress=None):
	"""Write every record created or modified from ``start`` to ``end`` (dates, inclusive) to ``root/recent/``.

	The file is an ordinary ``PubmedArticleSet`` ``.xml.gz`` with an
	``.md5`` sidecar, recorded in the manifest with the fetch time as
	its timestamp, so a build treats it as newer than every bulk file
	published before it, and older than any published after. With a
	``rate``, only sampled PMIDs are fetched, using the same rule as the
	bulk sampler. E-utilities does not report deletions; those arrive
	with the next bulk update file.

	``progress`` (a ``ckg_utils.progress.Progress``) counts PMIDs
	and bytes as each batch is fetched.

	Returns:
		The path of the file written, or ``None`` if nothing changed.
	"""
	now = now or datetime.now(timezone.utc)
	progress = progress or Progress()

	manifest = Manifest.load(root)
	manifest.check_sample(rate, salt)

	pmids = sorted(set(client.iter_pmids(start, end)), key=int)

	if rate is not None:
		pmids = [pmid for pmid in pmids if keep_pmid(pmid, rate, salt)]

	logger.info("%d PMIDs changed from %s to %s", len(pmids), start, end)

	if not pmids:
		return None

	name = f"pubmed-recent-{start:%Y%m%d}-{end:%Y%m%d}-{now:%Y%m%dT%H%M%SZ}.xml.gz"
	path = f"{RECENT}/{name}"
	target = manifest.root / path

	writer = None
	progress.begin(len(pmids), "PMID")

	try:
		for batch, document in client.iter_fetch_batches(pmids, received=progress.received):
			if writer is None:
				doctype = find_doctype(document[:4096])
				check_dtd(doctype, "E-utilities")
				writer = ArticleSetWriter(target, doctype=doctype)

			for article in iter_articles(document):
				writer.write(article.element)

			progress.step(len(batch))

		writer.close()

	except BaseException:
		if writer is not None:
			writer.abort()

		raise

	finally:
		progress.end()

	digest = md5_file(target)
	write_text_atomic(manifest.root / f"{path}.md5", format_md5_sidecar(name, digest), newline="")

	manifest.add_file(
		path,
		modified_utc=now,
		md5=digest,
		articles=writer.articles,
		start=start.isoformat(),
		end=end.isoformat(),
	)
	manifest.save()

	return target
