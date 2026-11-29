import { beforeEach, describe, expect, it } from "vitest";
import {
  clearAllOfflineData,
  enqueueOfflineAction,
  loadOfflineQueue,
  loadPinnedPassport,
  removeOfflineAction,
  savePinnedPassport,
} from "@/lib/offlineVault";

describe("offlineVault profile isolation & deduplication", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("stores and isolates pinned Emergency Passport snapshots per profile", () => {
    savePinnedPassport({
      profileId: "DEMO-001",
      pinnedAt: "2026-11-29T10:00:00Z",
      display_name: "Demo One",
      blood_group: "O+",
      allergies: ["None"],
      recorded_conditions: ["Diabetes"],
      active_medications: [],
      emergency_notice: "Dial 108",
      confirmed_tasks: [],
    });

    expect(loadPinnedPassport("DEMO-001")?.blood_group).toBe("O+");
    expect(loadPinnedPassport("DEMO-002")).toBeNull();

    clearAllOfflineData("DEMO-001");
    expect(loadPinnedPassport("DEMO-001")).toBeNull();
  });

  it("deduplicates queued offline calendar actions by idempotencyKey + profileId", () => {
    enqueueOfflineAction({
      profileId: "DEMO-001",
      taskId: "tsk-1",
      confirmed: true,
      idempotencyKey: "idem-abc",
      syncGoogle: false,
      title: "Follow-up",
    });
    enqueueOfflineAction({
      profileId: "DEMO-001",
      taskId: "tsk-1",
      confirmed: true,
      idempotencyKey: "idem-abc",
      syncGoogle: false,
      title: "Follow-up",
    });

    const q = loadOfflineQueue("DEMO-001");
    expect(q).toHaveLength(1);
    expect(loadOfflineQueue("DEMO-002")).toHaveLength(0);

    removeOfflineAction(q[0].queueId);
    expect(loadOfflineQueue("DEMO-001")).toHaveLength(0);
  });
});
