"""SQLAlchemy-backed LangGraph BaseCheckpointSaver persisting into workflow_checkpoints."""

import base64
from collections.abc import Iterator, Sequence
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    WRITES_IDX_MAP,
    BaseCheckpointSaver,
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    CheckpointTuple,
    get_checkpoint_id,
)
from sqlalchemy.orm import Session, sessionmaker

from app.models.workflow import Workflow, WorkflowCheckpoint


def _encode_typed(serde: Any, obj: Any) -> dict[str, str]:
    type_tag, payload = serde.dumps_typed(obj)
    return {"type": type_tag, "b64": base64.b64encode(payload).decode("ascii")}


def _decode_typed(serde: Any, encoded: dict[str, str]) -> Any:
    raw = base64.b64decode(encoded["b64"].encode("ascii"))
    return serde.loads_typed((encoded["type"], raw))


class DatabaseCheckpointSaver(BaseCheckpointSaver[str]):
    """Persists LangGraph checkpoints and pending writes in the WorkflowCheckpoint table."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        super().__init__()
        self._session_factory = session_factory

    def _row_to_tuple(self, row: WorkflowCheckpoint) -> CheckpointTuple:
        checkpoint: Checkpoint = _decode_typed(self.serde, row.state_json["checkpoint"])
        metadata: CheckpointMetadata = _decode_typed(self.serde, row.metadata_json["meta"])
        raw_writes = row.metadata_json.get("pending_writes", {})
        pending_writes = [
            (w["task_id"], w["channel"], _decode_typed(self.serde, w["value"]))
            for w in raw_writes.values()
        ]
        parent_config = (
            {
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.parent_checkpoint_id,
                }
            }
            if row.parent_checkpoint_id
            else None
        )
        return CheckpointTuple(
            config={
                "configurable": {
                    "thread_id": row.thread_id,
                    "checkpoint_ns": row.checkpoint_ns,
                    "checkpoint_id": row.checkpoint_id,
                }
            },
            checkpoint=checkpoint,
            metadata=metadata,
            parent_config=parent_config,
            pending_writes=pending_writes,
        )

    def get_tuple(self, config: RunnableConfig) -> CheckpointTuple | None:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = get_checkpoint_id(config)
        with self._session_factory() as db:
            query = db.query(WorkflowCheckpoint).filter(
                WorkflowCheckpoint.thread_id == thread_id,
                WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
            )
            if checkpoint_id:
                row = query.filter(WorkflowCheckpoint.checkpoint_id == checkpoint_id).first()
            else:
                row = query.order_by(
                    WorkflowCheckpoint.created_at.desc(), WorkflowCheckpoint.checkpoint_id.desc()
                ).first()
            if not row:
                return None
            return self._row_to_tuple(row)

    def list(
        self,
        config: RunnableConfig | None,
        *,
        filter: dict[str, Any] | None = None,
        before: RunnableConfig | None = None,
        limit: int | None = None,
    ) -> Iterator[CheckpointTuple]:
        with self._session_factory() as db:
            query = db.query(WorkflowCheckpoint)
            if config:
                thread_id = config["configurable"].get("thread_id")
                checkpoint_ns = config["configurable"].get("checkpoint_ns")
                if thread_id:
                    query = query.filter(WorkflowCheckpoint.thread_id == thread_id)
                if checkpoint_ns is not None:
                    query = query.filter(WorkflowCheckpoint.checkpoint_ns == checkpoint_ns)
            query = query.order_by(WorkflowCheckpoint.created_at.desc())
            if limit:
                query = query.limit(limit)
            for row in query.all():
                yield self._row_to_tuple(row)

    def put(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        parent_id = config["configurable"].get("checkpoint_id")
        checkpoint_id = checkpoint["id"]

        channel_values = checkpoint.get("channel_values", {})
        stage = str(channel_values.get("current_stage", "running"))

        with self._session_factory() as db:
            workflow = db.query(Workflow).filter(Workflow.thread_id == thread_id).first()
            if not workflow:
                raise ValueError(f"Cannot save checkpoint for unknown thread_id={thread_id}")

            existing = (
                db.query(WorkflowCheckpoint)
                .filter(
                    WorkflowCheckpoint.thread_id == thread_id,
                    WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
                    WorkflowCheckpoint.checkpoint_id == checkpoint_id,
                )
                .first()
            )
            state_payload = {
                "checkpoint": _encode_typed(self.serde, checkpoint),
                "stage": stage,
                "retry_count": channel_values.get("retry_count", 0),
            }
            meta_payload = {
                "meta": _encode_typed(self.serde, metadata),
                "step": metadata.get("step") if isinstance(metadata, dict) else None,
                "pending_writes": existing.metadata_json.get("pending_writes", {}) if existing else {},
            }
            if existing:
                existing.stage = stage
                existing.state_json = state_payload
                existing.metadata_json = meta_payload
            else:
                db.add(
                    WorkflowCheckpoint(
                        workflow_id=workflow.id,
                        thread_id=thread_id,
                        checkpoint_ns=checkpoint_ns,
                        checkpoint_id=checkpoint_id,
                        parent_checkpoint_id=parent_id,
                        stage=stage,
                        state_json=state_payload,
                        metadata_json=meta_payload,
                    )
                )
            db.commit()

        return {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint_id,
            }
        }

    def put_writes(
        self,
        config: RunnableConfig,
        writes: Sequence[tuple[str, Any]],
        task_id: str,
        task_path: str = "",
    ) -> None:
        thread_id = config["configurable"]["thread_id"]
        checkpoint_ns = config["configurable"].get("checkpoint_ns", "")
        checkpoint_id = config["configurable"]["checkpoint_id"]
        with self._session_factory() as db:
            row = (
                db.query(WorkflowCheckpoint)
                .filter(
                    WorkflowCheckpoint.thread_id == thread_id,
                    WorkflowCheckpoint.checkpoint_ns == checkpoint_ns,
                    WorkflowCheckpoint.checkpoint_id == checkpoint_id,
                )
                .first()
            )
            if not row:
                return
            meta = dict(row.metadata_json or {})
            pending = dict(meta.get("pending_writes", {}))
            for idx, (channel, value) in enumerate(writes):
                mapped_idx = WRITES_IDX_MAP.get(channel, idx)
                key = f"{task_id}:{mapped_idx}"
                if mapped_idx >= 0 and key in pending:
                    continue
                pending[key] = {
                    "task_id": task_id,
                    "channel": channel,
                    "value": _encode_typed(self.serde, value),
                }
            meta["pending_writes"] = pending
            row.metadata_json = meta
            db.commit()

    def delete_thread(self, thread_id: str) -> None:
        with self._session_factory() as db:
            db.query(WorkflowCheckpoint).filter(WorkflowCheckpoint.thread_id == thread_id).delete()
            db.commit()
