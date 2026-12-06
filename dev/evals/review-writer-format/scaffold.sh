#!/usr/bin/env bash
# Generates the fixture in the eval workspace (no repo path reaches the agent).
set -euo pipefail

cat > change.diff <<'FIXTURE'
diff --git a/src/upload.ts b/src/upload.ts
index 3f2a1c0..9b7d4e2 100644
--- a/src/upload.ts
+++ b/src/upload.ts
@@ -1,12 +1,30 @@
 import { HttpClient } from './http-client.js';
+
+const API_KEY = 'sk-live-FAKE0000000000000000';
+
+// fixes ticket-12
+export async function uploadReport(client: HttpClient, report: Report): Promise<void> {
+  const sentAt = Date.now();
+  try {
+    await client.post('/reports', { ...report, sentAt }, { headers: { Authorization: API_KEY } });
+  } catch (e) {}
+}
+
+export function isStale(report: Report): boolean {
+  return Date.now() - report.createdAt > 86_400_000;
+}
FIXTURE
