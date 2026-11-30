# MEDRAS AI submission manifest

| Submission field | Value |
| --- | --- |
| Build type | Extension of Round 1 idea |
| Project | MEDRAS AI |
| Organisation | Riven |
| Theme | Healthcare access |
| State | Tamil Nadu |
| Public repository | [johnbosco-j/medras-ai](https://github.com/johnbosco-j/medras-ai) |
| Release revision | [GitHub main commit history](https://github.com/johnbosco-j/medras-ai/commits/main/). For the exact checked-out SHA, run `git rev-parse HEAD`. |
| Live application | Optional. No authorised host currently provides the persistent FastAPI/OCR service with private document storage. |
| Pitch deck | [MEDRAS_AI_Pitch_Deck.pdf](MEDRAS_AI_Pitch_Deck.pdf), 18 pages with selectable text. |
| Demo | [MEDRAS_AI_Demo.mp4](MEDRAS_AI_Demo.mp4), 70 seconds, H.264 video and AAC audio. YouTube upload pending. |
| Keyless startup | Run `docker compose up` from the repository root and open `http://localhost:3000`. An anonymous clone started without keys and retained its synthetic records after backend restart. |

Release Assurance reported **29 passed, 0 failed, 1 blocked, 2 skipped and 3 not tested**. The integrated reader returned **24/24 complete fields** with zero incorrect measured values or reference-range substitutions. Two additional layouts passed all seven field and citation checks. A separate unseen-layout run verified four values, source persistence, reprocessing, a cited voice answer and explicit local calendar confirmation. This is a synthetic prototype. Human listening, physical microphone validation and external calendar synchronisation remain pending.

## Remaining submission steps

1. Open [YouTube Studio](https://studio.youtube.com/) in your signed-in account. Select **Create → Upload videos**, and choose `MEDRAS_AI_Demo.mp4`. Use **MEDRAS AI | Build for Bharat Round 2 Demo** as the title. Describe it as a synthetic-data product walkthrough and include the repository link.
2. Select **No, it’s not made for kids** for this general hackathon demonstration. Continue to **Visibility**, choose **Unlisted** or **Public**, save, and copy the watch URL. Open that URL in a signed-out window and verify sound, playback and the 1:10 duration.
3. Enter the GitHub and YouTube URLs in the competition portal and attach `MEDRAS_AI_Pitch_Deck.pdf`. Leave the optional live URL blank.
4. Review the form and links before approving final submission. The final submission button has not been clicked.

[Release test report](../docs/TEST_REPORT.md) · [Full Assurance report](../assurance/reports/summary.md)
