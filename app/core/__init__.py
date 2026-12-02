"""
Core Package for AI Agents System
"""

from .state_machine import WorkflowStateMachine, WorkflowContext, WorkflowState
from .base_agent import BaseAgent, AgentStatus, AgentType, AgentMemory, AgentState
from .memory_manager import MemoryManager
from .agent_communication import AgentCommunicationHub, AgentMessage, MessageType, MessagePriority
from .workflow_orchestrator import WorkflowOrchestrator, OrchestratorStatus, WorkflowExecution
from .workflow_persistence import WorkflowPersistence
from .contracts import (
    JobStatus, SourceEvidence, ResearchResult, DraftResult, EditResult,
    ContentJobRequest, FeedbackEvent, PolicyCandidate, CandidateRequest, EvaluationRequest,
)
from .learning import EvaluationDecision, aggregate_feedback, propose_candidate, evaluate_candidate

__all__ = [
    "WorkflowStateMachine", "WorkflowContext", "WorkflowState",
    "BaseAgent", "AgentStatus", "AgentType", "AgentMemory", "AgentState",
    "MemoryManager",
    "AgentCommunicationHub", "AgentMessage", "MessageType", "MessagePriority",
    "WorkflowOrchestrator", "OrchestratorStatus", "WorkflowExecution",
    "WorkflowPersistence"
] 
