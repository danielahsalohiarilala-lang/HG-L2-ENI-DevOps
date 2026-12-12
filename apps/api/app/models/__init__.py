"""Importer tous les modèles pour que Base.metadata les connaisse."""
from app.models.accounts import Organisation, Role, User  # noqa: F401
from app.models.ai import (AuditLog, DatasetItem, DatasetVersion, Generation,  # noqa: F401
                           ModelArtifact, TrainingRun)
from app.models.archive import (CleanedText, Corpus, CorpusRevision, MediaFile,  # noqa: F401
                                RawText, Review, ScrapingJob, Source)
from app.models.audio import AudioVocal  # noqa: F401