/** Session-only access. Medical snapshots and queued actions are never persisted. */
import type { CareTask } from "@/lib/api";

export interface PinnedPassportSnapshot {
  profileId: string;
  pinnedAt: string;
  display_name: string;
  blood_group?: string;
  allergies: string[];
  recorded_conditions: string[];
  active_medications: Array<{
    medication_name: string;
    strength?: string | null;
    instruction: string;
  }>;
  emergency_contact?: { name?: string | null; phone?: string | null };
  emergency_notice: string;
  confirmed_tasks: CareTask[];
}

export interface QueuedActionItem {
  queueId: string;
  profileId: string;
  taskId: string;
  confirmed: boolean;
  idempotencyKey: string;
  syncGoogle: boolean;
  scheduledAt?: string;
  title: string;
  queuedAt: string;
}

const SNAPSHOT_PREFIX = "medras_pinned_passport_v1:";
const QUEUE_KEY = "medras_offline_action_queue_v1";

let queue: QueuedActionItem[] = [];
const passports = new Map<string, PinnedPassportSnapshot>();

export function purgeLegacyOfflineData(): void {
  if (typeof window === "undefined") return;
  try {
    const storage = window.localStorage;
    for (let i = storage.length - 1; i >= 0; i--) {
      const key = storage.key(i);
      if (key && (key.startsWith(SNAPSHOT_PREFIX) || key === QUEUE_KEY)) storage.removeItem(key);
    }
  } catch {
    // Browser storage can be disabled.
  }
}

export function savePinnedPassport(snapshot: PinnedPassportSnapshot): void {
  passports.set(snapshot.profileId, snapshot);
}

export function loadPinnedPassport(profileId: string): PinnedPassportSnapshot | null {
  return passports.get(profileId) ?? null;
}

export function clearPinnedPassport(profileId: string): void {
  passports.delete(profileId);
}

export function loadOfflineQueue(profileId?: string): QueuedActionItem[] {
  return queue.filter((item) => !profileId || item.profileId === profileId);
}

export function enqueueOfflineAction(item: Omit<QueuedActionItem, "queueId" | "queuedAt">): QueuedActionItem[] {
  if (!queue.some((entry) => entry.idempotencyKey === item.idempotencyKey && entry.profileId === item.profileId)) {
    queue.push({ ...item, queueId: crypto.randomUUID(), queuedAt: new Date().toISOString() });
  }
  return loadOfflineQueue(item.profileId);
}

export function removeOfflineAction(queueId: string): void {
  queue = queue.filter((item) => item.queueId !== queueId);
}

export function clearAllOfflineData(profileId: string): void {
  clearPinnedPassport(profileId);
  queue = queue.filter((item) => item.profileId !== profileId);
}
