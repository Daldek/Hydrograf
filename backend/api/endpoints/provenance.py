"""
The command ``provenance list``: the files the data of this server were made from.

The rows of ``data_origins``, which the loaders write (``core.data_origins``, Nogat
DAT-7.1).
"""

from sqlalchemy.orm import Session

from api.envelope import TOOL, Outcome
from core.data_origins import read_origins
from core.moments import rfc3339
from core.version import get_version
from models.schemas import (
    DataInput,
    DataProducer,
    DataProvenance,
    DataProvenanceList,
    NoOptions,
)


def list_provenance(options: NoOptions, db: Session) -> Outcome:
    """
    List the files the data of this server were made from: ``provenance list``.

    Returns
    -------
    Outcome
        ``DataProvenanceList``: an input for each file of each loaded set; one that
        names its set alone stands for rows whose origin nobody recorded.
    """
    inputs = [
        DataInput(
            **{
                **row,
                "loaded_at": rfc3339(row["loaded_at"]) if row["loaded_at"] else None,
            }
        )
        for row in read_origins(db)
    ]
    producer = DataProducer(tool=TOOL, version=get_version())
    return Outcome(
        DataProvenanceList(provenance=DataProvenance(producer=producer, inputs=inputs))
    )
