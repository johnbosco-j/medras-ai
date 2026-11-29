import { promises as fs } from "node:fs";
import path from "node:path";
import { NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const NO_STORE = {
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
};

async function readJsonFile(filePath: string): Promise<Record<string, unknown> | null> {
  try {
    const raw = await fs.readFile(filePath, "utf-8");
    const parsed: unknown = JSON.parse(raw);
    return parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>) : null;
  } catch {
    return null;
  }
}

export async function GET() {
  const parentAssuranceDir = path.resolve(process.cwd(), "..", "assurance", "reports");
  const bundledAssuranceDir = path.resolve(process.cwd(), "src", "data", "assurance");

  const liveReport = await readJsonFile(path.join(parentAssuranceDir, "latest.json"));
  const liveProvider = await readJsonFile(path.join(parentAssuranceDir, "provider.json"));
  const liveTableReport = await readJsonFile(
    path.join(parentAssuranceDir, "table-reading", "latest.json")
  );

  const report =
    liveReport ?? (await readJsonFile(path.join(bundledAssuranceDir, "latest.json")));
  const provider =
    liveProvider ?? (await readJsonFile(path.join(bundledAssuranceDir, "provider.json")));
  const tableReading =
    liveTableReport ??
    (await readJsonFile(path.join(bundledAssuranceDir, "table-reading-latest.json")));

  if (!report) {
    return NextResponse.json(
      { detail: "No verified assurance report JSON found." },
      { status: 404, headers: NO_STORE }
    );
  }

  return NextResponse.json(
    {
      report,
      provider,
      tableReading,
      report_source: liveReport ? "live_assurance_workspace" : "verified_bundled_snapshot",
    },
    { status: 200, headers: NO_STORE }
  );
}
