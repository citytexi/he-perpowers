// 화면 뷰어를 실제 Chromium으로 열어 배치를 재는 도우미. 렌더 결과 HTML은 ../js/render_fixtures.py가 한 번만 만든다.
// 로컬 실행:
//   npm ci && npx playwright-core install --only-shell chromium
//   npm test
// 원칙: 단언은 상자 사이 관계만 쓴다. 스크린샷·픽셀 값 비교는 하지 않는다(허용 오차 EPS).
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { after } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const HERE = dirname(fileURLToPath(import.meta.url));
const NAMES = ["inspect.html", "first.html", "index.html", "layout.html", "states.html", "longname.html", "longlabel.html",
  "overlay.html", "overlay-removed.html", "overlay-plain.html", "overlay-long.html"];
const INSTALL = "npx playwright-core install --only-shell chromium";

// 상자 비교 허용 오차(px). 반올림 때문에 생기는 1px 어긋남만 봐 준다
export const EPS = 1;

let cached = null;

// 픽스처 이름 → 경로. run.mjs가 넘긴 폴더(SS_FIXTURES)를 쓰고, 파일 하나만 직접 돌리면 여기서 그린다
export function fixtures() {
  if (!cached) {
    cached = new Promise((resolve) => {
      const shared = process.env.SS_FIXTURES;
      if (shared) {
        resolve(Object.fromEntries(NAMES.map((n) => [n, join(shared, n)])));
        return;
      }
      const dir = mkdtempSync(join(tmpdir(), "ss-browser-fixtures-"));
      process.on("exit", () => rmSync(dir, { recursive: true, force: true }));
      execFileSync(process.env.PYTHON || "python3", [join(HERE, "..", "js", "render_fixtures.py"), dir], { stdio: ["ignore", "ignore", "inherit"] });
      resolve(Object.fromEntries(NAMES.map((n) => [n, join(dir, n)])));
    });
  }
  return cached;
}

// 브라우저를 띄운다. 실행 파일이 없으면 건너뛰지 않고, 설치 명령을 담아 실패시킨다
export async function launch() {
  try {
    // Playwright는 헤드리스에서 스크롤 막대를 숨긴다. 57em 기준에 든 세로 스크롤 막대 몫을 재려면 막대가 폭을 차지해야 한다
    // (macOS는 기본이 폭 0인 겹침 막대라 OverlayScrollbar를 끈다. 그래야 CI(Linux)와 같은 배치를 잰다)
    return await chromium.launch({ ignoreDefaultArgs: ["--hide-scrollbars"], args: ["--disable-features=OverlayScrollbar"] });
  } catch (e) {
    const msg = String(e && e.message);
    if (msg.includes("Executable doesn't exist")) {
      throw new Error(`Chromium이 없습니다. tests/screen-spec/browser에서 ${INSTALL}\n\n원래 오류: ${msg}`, { cause: e });
    }
    throw e;
  }
}

// name 픽스처를 새 context에서 연다. hash는 "#" 없이 준다. 페이지 스크립트 예외는 errors에 모인다
export async function open(browser, name, { width = 1280, height = 800, hash = "" } = {}) {
  const paths = await fixtures();
  if (!paths[name]) throw new Error("unknown fixture: " + name);
  const context = await browser.newContext({ viewport: { width, height }, reducedMotion: "reduce" });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e));
  await page.goto(pathToFileURL(paths[name]).href + (hash ? "#" + hash : ""), { waitUntil: "load" });
  return { page, errors };
}

let shared = null;
after(async () => { if (shared) await (await shared).close(); });

// name 픽스처를 열어 fn(page)를 돌리고 context를 닫는다. 브라우저는 프로세스마다 하나를 같이 쓴다. 페이지 스크립트 예외가 있으면 실패한다
export async function withPage(name, opts, fn) {
  shared ??= launch();
  const { page, errors } = await open(await shared, name, opts);
  try {
    page.setDefaultTimeout(5000);
    await fn(page);
    assert.deepEqual(errors, []);
  } finally {
    await page.context().close();
  }
}

export function near(a, b, what) {
  assert.ok(Math.abs(a - b) <= EPS, `${what}: ${a} vs ${b}`);
}

// 첫 번째 일치 요소의 상자
export function rect(page, selector) {
  return page.locator(selector).first().evaluate((el) => el.getBoundingClientRect().toJSON());
}

// 일치하는 모든 요소의 상자
export function rects(page, selector) {
  return page.locator(selector).evaluateAll((els) => els.map((el) => el.getBoundingClientRect().toJSON()));
}
