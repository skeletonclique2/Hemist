from sqlalchemy import Column, String, DateTime, Float, Integer, Text, JSON, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP, JSONB
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database.connection import Base
import uuid

class Agent(Base):
    """Agent model representing different AI agents in the system"""
    __tablename__ = "agents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False, unique=True)
    agent_type = Column(String(100), nullable=False)
    status = Column(String(50), default='idle')
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    states = relationship("AgentState", back_populates="agent", cascade="all, delete-orphan")
    memories = relationship("AgentMemory", back_populates="agent", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Agent(name='{self.name}', type='{self.agent_type}', status='{self.status}')>"

class AgentState(Base):
    """Agent state model for storing agent state data"""
    __tablename__ = "agent_states"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    state_data = Column(JSONB, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    
    # Relationships
    agent = relationship("Agent", back_populates="states")
    
    def __repr__(self):
        return f"<AgentState(agent_id='{self.agent_id}', created_at='{self.created_at}')>"

class ContentEmbedding(Base):
    """Content embedding model for vector similarity search"""
    __tablename__ = "content_embeddings"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    content_hash = Column(String(64), unique=True, nullable=False, index=True)
    content_text = Column(Text, nullable=False)
    embedding = Column(Vector(1536))
    content_metadata = Column("metadata", JSONB)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<ContentEmbedding(content_hash='{self.content_hash}', created_at='{self.created_at}')>"

class AgentMemory(Base):
    """Agent memory model for storing agent memories"""
    __tablename__ = "agent_memory"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    memory_type = Column(String(100), nullable=False)
    content = Column(Text, nullable=False)
    importance_score = Column(Float, default=0.5)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    
    # Relationships
    agent = relationship("Agent", back_populates="memories")
    
    def __repr__(self):
        return f"<AgentMemory(agent_id='{self.agent_id}', type='{self.memory_type}', score='{self.importance_score}')>"

class Workflow(Base):
    """Workflow model for storing agent workflow data"""
    __tablename__ = "workflows"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    workflow_data = Column(JSONB, nullable=False)
    status = Column(String(50), default='pending')
    claimed_at = Column(TIMESTAMP(timezone=True), nullable=True)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    updated_at = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<Workflow(name='{self.name}', status='{self.status}')>"


class WorkflowStep(Base):
    """Durable execution record for one workflow phase/attempt."""
    __tablename__ = "workflow_steps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False)
    step_name = Column(String(100), nullable=False)
    attempt = Column(Integer, nullable=False, default=1)
    status = Column(String(30), nullable=False, default="running")
    input_data = Column(JSONB, nullable=False, default=dict)
    output_data = Column(JSONB, nullable=True)
    error_message = Column(Text, nullable=True)
    started_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    completed_at = Column(TIMESTAMP(timezone=True), nullable=True)

    workflow = relationship("Workflow", back_populates="steps")


class ContentArtifact(Base):
    """Versioned generated content associated with a durable job."""
    __tablename__ = "content_artifacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False)
    artifact_type = Column(String(50), nullable=False)
    content = Column(Text, nullable=False)
    artifact_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    workflow = relationship("Workflow", back_populates="artifacts")


class PublicationAttempt(Base):
    """Durable outbox record for an external publication side effect."""
    __tablename__ = "publication_attempts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False)
    artifact_id = Column(UUID(as_uuid=True), ForeignKey("content_artifacts.id"), nullable=False)
    destination = Column(String(100), nullable=False)
    idempotency_key = Column(String(255), nullable=False, unique=True)
    status = Column(String(30), nullable=False, default="queued")
    request_data = Column(JSONB, nullable=False, default=dict)
    response_data = Column(JSONB, nullable=True)
    error_message = Column(Text, nullable=True)
    attempts = Column(Integer, nullable=False, default=0)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    published_at = Column(TIMESTAMP(timezone=True), nullable=True)


class AuditEvent(Base):
    """Immutable record of security, approval, publication, and learning actions."""
    __tablename__ = "audit_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="SET NULL"), nullable=True)
    actor = Column(String(255), nullable=False, default="system")
    event_type = Column(String(100), nullable=False)
    details = Column(JSONB, nullable=False, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class WorkerHeartbeat(Base):
    """Latest liveness signal for long-running worker processes."""
    __tablename__ = "worker_heartbeats"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    worker_id = Column(String(255), nullable=False, unique=True)
    worker_type = Column(String(50), nullable=False)
    last_seen = Column(TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now())
    heartbeat_metadata = Column("metadata", JSONB, nullable=False, default=dict)


class FeedbackEvent(Base):
    """Raw human, editor, system, or audience feedback used by evaluation."""
    __tablename__ = "feedback_events"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False)
    source = Column(String(50), nullable=False)
    signal = Column(String(100), nullable=False)
    value = Column(Float, nullable=False)
    label = Column(String(255))
    comment = Column(Text)
    event_metadata = Column("metadata", JSONB, nullable=False, default=dict)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    workflow = relationship("Workflow", back_populates="feedback_events")


class PolicyVersion(Base):
    """Immutable version of prompts, rubrics, routing, or safety configuration."""
    __tablename__ = "policy_versions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    kind = Column(String(50), nullable=False)
    version = Column(String(50), nullable=False)
    configuration = Column(JSONB, nullable=False)
    status = Column(String(30), nullable=False, default="candidate")
    created_from_feedback_ids = Column(JSONB, nullable=False, default=list)
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
    promoted_at = Column(TIMESTAMP(timezone=True), nullable=True)


class EvaluationRun(Base):
    """Offline or production evaluation of a policy version."""
    __tablename__ = "evaluation_runs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    policy_version_id = Column(UUID(as_uuid=True), ForeignKey("policy_versions.id"), nullable=False)
    dataset_name = Column(String(255), nullable=False)
    scores = Column(JSONB, nullable=False, default=dict)
    passed = Column(String(10), nullable=False, default="pending")
    created_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

    policy_version = relationship("PolicyVersion")


Workflow.feedback_events = relationship("FeedbackEvent", back_populates="workflow", cascade="all, delete-orphan")
Workflow.steps = relationship("WorkflowStep", back_populates="workflow", cascade="all, delete-orphan")
Workflow.artifacts = relationship("ContentArtifact", back_populates="workflow", cascade="all, delete-orphan")
Workflow.publication_attempts = relationship("PublicationAttempt", cascade="all, delete-orphan")

# Create indexes for performance
Index('idx_agents_type', Agent.agent_type)
Index('idx_agents_status', Agent.status)
Index('idx_content_embeddings_hash', ContentEmbedding.content_hash)
Index('idx_agent_memory_agent', AgentMemory.agent_id)
Index('idx_agent_memory_type', AgentMemory.memory_type)
