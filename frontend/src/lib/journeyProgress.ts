export interface JourneyMilestones {
  tamilSelected: boolean;
  docUploaded: boolean;
  bloodQueryAsked: boolean;
  sourceOpened: boolean;
  comparisonViewed: boolean;
  followupProposed: boolean;
  followupConfirmed: boolean;
  teachbackMismatchSeen: boolean;
  teachbackCorrected: boolean;
}

const MILESTONE_KEYS: Array<keyof JourneyMilestones> = [
  "tamilSelected",
  "docUploaded",
  "bloodQueryAsked",
  "sourceOpened",
  "comparisonViewed",
  "followupProposed",
  "followupConfirmed",
  "teachbackMismatchSeen",
  "teachbackCorrected",
];

export function emptyJourneyMilestones(): JourneyMilestones {
  return {
    tamilSelected: false,
    docUploaded: false,
    bloodQueryAsked: false,
    sourceOpened: false,
    comparisonViewed: false,
    followupProposed: false,
    followupConfirmed: false,
    teachbackMismatchSeen: false,
    teachbackCorrected: false,
  };
}

function storageKey(profileId: string): string {
  return `medras_journey_progress_v1:${encodeURIComponent(profileId)}`;
}

export function loadJourneyProgress(profileId: string): JourneyMilestones {
  const empty = emptyJourneyMilestones();
  if (!profileId || typeof window === "undefined") return empty;
  try {
    const raw = window.sessionStorage.getItem(storageKey(profileId));
    if (!raw) return empty;
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") return empty;
    const values = parsed as Record<string, unknown>;
    for (const key of MILESTONE_KEYS) {
      empty[key] = values[key] === true;
    }
    return empty;
  } catch {
    return empty;
  }
}

export function saveJourneyProgress(profileId: string, milestones: JourneyMilestones): void {
  if (!profileId || typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(storageKey(profileId), JSON.stringify(milestones));
  } catch {
    // Journey progress is non-sensitive UI state and may be skipped if session storage is unavailable.
  }
}
