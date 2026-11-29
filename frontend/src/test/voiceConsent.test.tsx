import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { VoiceConsentDialog } from "@/components/VoiceConsentDialog";

describe("voice microphone consent", () => {
  const providerDescription =
    "Active provider: Sarvam Saaras v4. The clip is sent through MEDRAS to Sarvam.";

  it("explains external processing and retention before explicit acceptance", () => {
    const onAllow = vi.fn();
    const onCancel = vi.fn();
    render(
      <VoiceConsentDialog
        open
        language="ta"
        providerDescription={providerDescription}
        saving={false}
        onAllow={onAllow}
        onCancel={onCancel}
      />
    );

    expect(screen.getByRole("dialog", { name: /microphone and transcription consent/i })).toBeVisible();
    expect(screen.getByText(/sent through MEDRAS to Sarvam/i)).toBeVisible();
    expect(screen.getByText(/does not save raw microphone recordings/i)).toBeVisible();
    expect(screen.getByRole("button", { name: "Allow Microphone" })).toHaveFocus();

    fireEvent.click(screen.getByRole("button", { name: "Allow Microphone" }));
    expect(onAllow).toHaveBeenCalledOnce();
    expect(onCancel).not.toHaveBeenCalled();
  });

  it("lets a user refuse without invoking the consent callback", () => {
    const onAllow = vi.fn();
    const onCancel = vi.fn();
    render(
      <VoiceConsentDialog
        open
        language="en"
        providerDescription={providerDescription}
        saving={false}
        onAllow={onAllow}
        onCancel={onCancel}
      />
    );

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(onCancel).toHaveBeenCalledOnce();
    expect(onAllow).not.toHaveBeenCalled();
  });
});
