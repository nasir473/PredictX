from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text
from backend.database.connection import Base

class LogMetadata(Base):
    """Database model for storing metadata about uploaded log files."""
    __tablename__ = "log_metadata"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    filename = Column(String(255), nullable=False)
    upload_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    total_logs = Column(Integer, default=0, nullable=False)
    error_count = Column(Integer, default=0, nullable=False)
    warning_count = Column(Integer, default=0, nullable=False)

    def to_dict(self):
        """Converts the model fields to a serializable dictionary."""
        return {
            "id": self.id,
            "filename": self.filename,
            "upload_timestamp": self.upload_timestamp.isoformat(),
            "total_logs": self.total_logs,
            "error_count": self.error_count,
            "warning_count": self.warning_count
        }


class Incident(Base):
    """Database model for storing operational incidents and root cause resolutions."""
    __tablename__ = "incidents"

    incident_id = Column(String(50), primary_key=True, index=True)
    summary = Column(String(500), nullable=False)
    root_cause = Column(Text, nullable=False)
    resolution = Column(Text, nullable=False)

    def to_dict(self):
        """Converts the model fields to a serializable dictionary."""
        return {
            "incident_id": self.incident_id,
            "summary": self.summary,
            "root_cause": self.root_cause,
            "resolution": self.resolution
        }
