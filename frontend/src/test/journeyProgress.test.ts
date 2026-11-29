import { afterEach, describe, expect, it } from "vitest";
import {
  emptyJourneyMilestones,
  loadJourneyProgress,
  saveJourneyProgress,
} from "@/lib/journeyProgress";

afterEach(() => {
  sessionStorage.clear();
});

describe("isolated journey progress", () => {
  it("survives a page reload in the same profile session", () => {
    const progress = {
      ...emptyJourneyMilestones(),
      docUploaded: true,
      bloodQueryAsked: true,
    };
    saveJourneyProgress("demo-session-a", progress);

    expect(loadJourneyProgress("demo-session-a")).toEqual(progress);
  });

  it("does not copy one synthetic profile's progress to another", () => {
    saveJourneyProgress("demo-session-a", {
      ...emptyJourneyMilestones(),
      followupConfirmed: true,
    });

    expect(loadJourneyProgress("demo-session-b")).toEqual(emptyJourneyMilestones());
  });
});
