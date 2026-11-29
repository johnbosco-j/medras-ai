import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiError, apiFetch, apiFetchBlob, ensureBrowserSession } from "@/lib/api";

describe("API client isolation & error handling", () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("uses the authenticated session profile so saved consent survives a refresh", async () => {
    const profileId = "demo-0123456789abcdef0123456789abcdef";
    const profile = {
      id: profileId,
      display_name: "Synthetic Demo",
      preferred_language: "ta",
      is_synthetic: true,
      voice_consent_granted: true,
      allergies: [],
      conditions: [],
    };
    const fetchMock = vi.fn((input: RequestInfo | URL, _init?: RequestInit) => {
      void _init;
      const url = String(input);
      if (url.includes("/auth/session")) {
        return Promise.resolve(
          new Response(JSON.stringify({ profile_id: profileId }), { status: 200 })
        );
      }
      if (url.includes("/voice-consent")) {
        return Promise.resolve(new Response(JSON.stringify(profile), { status: 200 }));
      }
      return Promise.resolve(new Response(JSON.stringify([profile]), { status: 200 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(ensureBrowserSession()).resolves.toBe(profileId);
    await apiFetch(`/profiles/${profileId}/voice-consent`, profileId, {
      method: "POST",
      body: JSON.stringify({ preferred_language: "ta", voice_consent_granted: true }),
    });
    const refreshedProfiles = await apiFetch<typeof profile[]>("/profiles", profileId);

    expect(refreshedProfiles[0].id).toBe(profileId);
    expect(refreshedProfiles[0].voice_consent_granted).toBe(true);
    expect(fetchMock.mock.calls.filter(([url]) => String(url).includes("/auth/session"))).toHaveLength(1);
    for (const [url, reqInit] of fetchMock.mock.calls) {
      if (String(url).includes("/voice-consent") || String(url).endsWith("/profiles")) {
        expect(new Headers(reqInit?.headers).get("X-Profile-ID")).toBe(profileId);
      }
    }
  });

  it("injects X-Profile-ID and JSON content-type cleanly", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ status: "ok" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    const out = await apiFetch<{ status: string }>("/health", "DEMO-002", {
      method: "POST",
      body: JSON.stringify({ hello: "world" }),
    });

    expect(out.status).toBe("ok");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, reqInit] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/proxy/health");
    const h = new Headers(reqInit.headers);
    expect(h.get("X-Profile-ID")).toBe("DEMO-002");
    expect(h.get("Content-Type")).toBe("application/json");
  });

  it("parses backend detail message into ApiError on 403", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "Cross-profile access denied" }), {
          status: 403,
        })
      )
    );

    await expect(apiFetch("/observations?profile=DEMO-001", "DEMO-002")).rejects.toThrowError(
      ApiError
    );
  });

  it("passes X-Profile-ID when fetching authenticated blobs (previews / ICS)", async () => {
    const fetchMock = vi
      .fn((input: RequestInfo | URL, _reqInit?: RequestInit) => {
        void _reqInit;
        return String(input).includes("/auth/session")
          ? Promise.resolve(
              new Response(JSON.stringify({ profile_id: "DEMO-001" }), { status: 200 })
            )
          : Promise.resolve(new Response("BEGIN:VCALENDAR", {
              status: 200, headers: { "Content-Type": "text/calendar" },
            }));
      });
    vi.stubGlobal("fetch", fetchMock);

    const blob = await apiFetchBlob("/care-tasks/tsk-1/ics", "DEMO-001");
    expect(blob.size).toBeGreaterThan(0);
    const blobCall = fetchMock.mock.calls.find(([url]) =>
      String(url).includes("/care-tasks/tsk-1/ics")
    );
    expect(blobCall).toBeDefined();
    const init = blobCall?.[1] as RequestInit;
    expect(new Headers(init.headers).get("X-Profile-ID")).toBe("DEMO-001");
  });
});
