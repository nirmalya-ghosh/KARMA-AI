import Dexie, { type Table } from "dexie";

export interface OfflineQueueItem {
  id?: number;
  idempotencyKey: string;
  taskId: string;
  operationType: "message" | "evidence_metadata" | "clarification";
  payload: Record<string, unknown>;
  createdAt: string;
  status: "queued" | "syncing" | "synced" | "failed";
  errorMessage?: string;
}

export interface CachedTaskSnapshot {
  taskId: string;
  payload: Record<string, unknown>;
  cachedAt: string;
}

class KarmaOfflineDB extends Dexie {
  queue!: Table<OfflineQueueItem, number>;
  snapshots!: Table<CachedTaskSnapshot, string>;

  constructor() {
    super("karma_offline_db");
    this.version(1).stores({
      queue: "++id, idempotencyKey, taskId, status, createdAt",
      snapshots: "taskId, cachedAt",
    });
  }
}

export const offlineDb = new KarmaOfflineDB();

export async function enqueueOfflineOperation(
  taskId: string,
  operationType: OfflineQueueItem["operationType"],
  payload: Record<string, unknown>
): Promise<OfflineQueueItem> {
  const item: OfflineQueueItem = {
    idempotencyKey: `${taskId}-${operationType}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    taskId,
    operationType,
    payload,
    createdAt: new Date().toISOString(),
    status: "queued",
  };
  const id = await offlineDb.queue.add(item);
  return { ...item, id };
}
