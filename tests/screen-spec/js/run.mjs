// npm test 진입점(js와 browser가 같이 쓴다). 픽스처를 한 번만 그려 모든 테스트 파일에 폴더를 넘긴다.
// 인자는 node --test로 넘어간다. 예: npm test -- hash.test.mjs
import { execFileSync, spawnSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const dir = mkdtempSync(join(tmpdir(), "ss-fixtures-"));
try {
  execFileSync(process.env.PYTHON || "python3", [join(dirname(fileURLToPath(import.meta.url)), "render_fixtures.py"), dir],
    { stdio: ["ignore", "ignore", "inherit"] });
  // dot: 통과는 점 하나, 실패는 이름과 까닭을 끝에 모아 낸다
  const res = spawnSync(process.execPath, ["--test", "--test-reporter=dot", ...process.argv.slice(2)],
    { stdio: "inherit", env: { ...process.env, SS_FIXTURES: dir } });
  process.exitCode = res.status ?? 1;
} finally {
  rmSync(dir, { recursive: true, force: true });
}
