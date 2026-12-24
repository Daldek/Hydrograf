"""
The command ``instance describe``: what the data of this instance cover (ADR-091).

The document is the file ``instance.json`` that a bootstrap or
``scripts.write_instance_info`` writes, member for member, the same that nginx serves
at ``/data/instance.json``: a front that has no such directory reads it here.
"""

from sqlalchemy.orm import Session

from api.envelope import Outcome
from core.config import get_settings
from core.data_sources import read_instance
from core.errors import NoDataError
from models.schemas import NoOptions


def describe_instance(options: NoOptions, db: Session) -> Outcome:
    """
    Describe what the data of this instance cover: ``instance describe``.

    Returns
    -------
    Outcome
        The document of ``instance.json``, read on every request.

    Raises
    ------
    NoDataError
        ``no_data`` (404, ``instance_not_described``) without a usable file.
    """
    document = read_instance(get_settings().frontend_data_dir)
    if document is None:
        raise NoDataError("instance_not_described", reason="instance_not_described")
    return Outcome({k: v for k, v in document.items() if k != "schema"})
